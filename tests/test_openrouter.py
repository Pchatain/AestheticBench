"""Retries and progress reporting in the OpenRouter client."""

from unittest.mock import MagicMock, patch

import httpx
import pytest

from aestheticbench.openrouter import (
    BatchStats,
    Config,
    OpenRouterClient,
    ProgressReport,
)


@pytest.fixture
def config():
    """Create a test config."""
    return Config(
        api_key="test-key",
        max_retries=5,
        initial_backoff=0.01,  # Fast for tests
        max_backoff=0.1,
    )


@pytest.fixture
def client(config):
    """Create a test client."""
    with OpenRouterClient(config) as client:
        yield client


class TestChatCompletionRetry:
    def test_successful_request(self, client):
        """chat_completion should return response on success."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "Hello!"}}]
        }
        mock_response.raise_for_status = MagicMock()
        
        with patch.object(client._client, "post", return_value=mock_response):
            result = client.chat_completion("Hi", model="test-model")
        
        assert result == "Hello!"


class TestBatchRetryOnConnectionError:
    def test_retries_on_connection_error(self, client):
        """batch_chat_completions should retry on connection errors."""
        call_count = 0
        
        def mock_post(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise httpx.ConnectError("Connection failed")
            
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "choices": [{"message": {"content": "Success!"}}]
            }
            mock_response.raise_for_status = MagicMock()
            return mock_response
        
        with patch.object(client._client, "post", side_effect=mock_post):
            results = client.batch_chat_completions(
                ["test message"],
                model="test-model",
                max_workers=0,  # Sequential for predictable testing
            )
        
        assert len(results) == 1
        assert results[0][2] == "Success!"
        assert call_count == 3  # 2 failures + 1 success

    def test_fails_after_max_retries(self, client):
        """batch_chat_completions should fail after max retries on connection errors."""
        def mock_post(*args, **kwargs):
            raise httpx.ConnectError("Connection failed")
        
        with patch.object(client._client, "post", side_effect=mock_post):
            results = client.batch_chat_completions(
                ["test message"],
                model="test-model",
                max_workers=0,
            )
        
        assert len(results) == 1
        assert results[0][2] is None  # Failed

    def test_retries_on_timeout(self, client):
        """batch_chat_completions should retry on timeout."""
        call_count = 0
        
        def mock_post(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise httpx.TimeoutException("Timeout")
            
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "choices": [{"message": {"content": "After timeout"}}]
            }
            mock_response.raise_for_status = MagicMock()
            return mock_response
        
        with patch.object(client._client, "post", side_effect=mock_post):
            results = client.batch_chat_completions(
                ["test message"],
                model="test-model",
                max_workers=0,
            )
        
        assert len(results) == 1
        assert results[0][2] == "After timeout"

    def test_retries_on_rate_limit(self, client):
        """batch_chat_completions should retry on 429 rate limit."""
        call_count = 0
        
        def mock_post(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                response = MagicMock()
                response.status_code = 429
                response.headers = {"Retry-After": "0.01"}
                raise httpx.HTTPStatusError(
                    "Rate limited",
                    request=MagicMock(),
                    response=response
                )
            
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "choices": [{"message": {"content": "After rate limit"}}]
            }
            mock_response.raise_for_status = MagicMock()
            return mock_response
        
        with patch.object(client._client, "post", side_effect=mock_post):
            results = client.batch_chat_completions(
                ["test message"],
                model="test-model",
                max_workers=0,
            )
        
        assert len(results) == 1
        assert results[0][2] == "After rate limit"


class TestProgressReport:
    """A background run's log must say how far along it is, with an ETA."""

    def _report(self, total, times):
        clock = iter(times).__next__
        lines = []
        return ProgressReport("m", total, every=30, clock=clock, out=lines.append), BatchStats(), lines

    def test_prints_every_interval_and_at_the_end_with_eta(self):
        report, stats, lines = self._report(4, [0, 10, 31, 40, 50])
        for _ in range(4):
            stats.completed += 1
            report.tick(stats)
        assert len(lines) == 2                      # at t=31 and at the end, not at t=10
        assert "2/4" in lines[0] and "ETA" in lines[0] and "ETA ?" not in lines[0]
        assert "4/4" in lines[1] and "done" in lines[1]

    def test_counts_failures(self):
        report, stats, lines = self._report(1, [0, 5])
        stats.failed = 1
        report.tick(stats)
        assert lines and "1/1 (1 failed)" in lines[0]


def _reply(content, finish_reason="stop", usage=None):
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {"choices": [{"message": {"content": content}, "finish_reason": finish_reason}],
                                  "usage": usage or {}}
    response.raise_for_status = MagicMock()
    return response


class TestMaxTokens:
    """A token cap keeps OpenRouter's up-front reservation per request small,
    but a reply cut off by the cap must never be stored as if it were complete."""

    def test_every_request_carries_the_cap(self, config):
        sent = []
        with OpenRouterClient(Config(api_key="k", max_tokens=1234)) as client, \
                patch.object(client._client, "post", side_effect=lambda url, json: sent.append(json) or _reply("ok")):
            client.batch_chat_completions(["a", "b"], model="m", max_workers=0)
        assert [body["max_tokens"] for body in sent] == [1234, 1234]

    def test_a_reply_cut_off_by_the_cap_counts_as_failed(self, client):
        with patch.object(client._client, "post", return_value=_reply("half an ans", finish_reason="length")):
            results = client.batch_chat_completions(["q"], model="m", max_workers=0)
        assert results[0][2] is None

    def test_a_complete_reply_is_kept(self, client):
        with patch.object(client._client, "post", return_value=_reply("whole answer")):
            results = client.batch_chat_completions(["q"], model="m", max_workers=0)
        assert results[0][2] == "whole answer"

    def test_the_run_reports_the_most_output_and_reasoning_tokens_used(self, client, capsys):
        usages = iter([{"completion_tokens": 900, "completion_tokens_details": {"reasoning_tokens": 700}},
                       {"completion_tokens": 4100, "completion_tokens_details": {"reasoning_tokens": 3500}}])
        with patch.object(client._client, "post", side_effect=lambda url, json: _reply("x", usage=next(usages))):
            client.batch_chat_completions(["a", "b"], model="m", max_workers=0)
        out = capsys.readouterr().out
        assert "4100" in out and "3500" in out
