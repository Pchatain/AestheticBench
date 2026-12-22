"""Sending prompts to models through OpenRouter.

Every request is one user message holding the prompt text, with nothing else:
no system prompt and no temperature setting, so each provider's defaults apply.
That is true both for the models being benchmarked and for the judge.

The one setting sent is a generous max_tokens cap (Config.max_tokens). It is
there for billing, not to shape answers: OpenRouter reserves each request's
worst-case cost up front, and without a cap that worst case is the model's
whole output limit, so many requests in flight fail with 402 even when the
balance covers the real cost. A reply the cap cut off is treated as a failed
request and never stored, so every stored reply is one the model finished on
its own, the same as with no cap. After each batch the most output and
reasoning tokens any reply used are printed, to check the cap stays generous.

The key is read from OPENROUTER_API_KEY. Nothing loads .env.local for you, so
commands that send requests are run as `uv run --env-file .env.local ...`.
"""

from __future__ import annotations

import os
import random
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, replace

import httpx

CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"
MODELS_URL = "https://openrouter.ai/api/v1/models"


def say(line: str) -> None:
    # Flushed, because stdout piped to a log is block-buffered: unflushed
    # lines would only appear when the run ends.
    print(line, flush=True)


@dataclass(frozen=True)
class Config:
    api_key: str
    max_workers: int = 64  # requests in flight at once
    max_tokens: int = 32_000  # output cap, reasoning included; see the module docstring
    request_timeout: int = 120
    max_retries: int = 5
    initial_backoff: float = 1.0
    max_backoff: float = 60.0

    @classmethod
    def from_env(cls) -> Config:
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise SystemExit("OPENROUTER_API_KEY not found. Run with: uv run --env-file .env.local ...")
        return cls(api_key=api_key)

    def with_workers(self, max_workers: int) -> Config:
        return replace(self, max_workers=max_workers)

    def with_max_tokens(self, max_tokens: int) -> Config:
        return replace(self, max_tokens=max_tokens)


class CutOff(Exception):
    """The reply stopped because it reached max_tokens, so it is incomplete."""


@dataclass
class BatchStats:
    total: int = 0
    completed: int = 0
    failed: int = 0
    retries: int = 0
    rate_limited: int = 0


class ProgressReport:
    """A plain progress line with an ETA every `every` seconds and at the end,
    so a background run's log always says how far along it is."""

    def __init__(self, label: str, total: int, every: float = 30.0,
                 clock: Callable[[], float] = time.monotonic,
                 out: Callable[[str], None] = say):
        self.label, self.total, self.every = label, total, every
        self.clock, self.out = clock, out
        self.start = self.last = clock()

    def tick(self, stats: BatchStats) -> None:
        now = self.clock()
        done = stats.completed + stats.failed
        if done < self.total and now - self.last < self.every:
            return
        self.last = now
        elapsed = now - self.start
        rate = done / elapsed if elapsed > 0 else 0.0
        eta = (f"ETA {time.strftime('%H:%M', time.localtime(time.time() + (self.total - done) / rate))}"
               if 0 < done < self.total and rate > 0 else "done" if done >= self.total else "ETA ?")
        self.out(f"  [progress] {self.label}: {done}/{self.total} "
                 f"({stats.failed} failed), {rate * 60:.0f}/min, {eta}")


class OpenRouterClient:
    def __init__(self, config: Config):
        self.config = config
        self._client = httpx.Client(
            headers={"Authorization": f"Bearer {config.api_key}", "X-Title": "AestheticBench"},
            timeout=config.request_timeout,
        )

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._client.close()

    def available_models(self) -> set[str]:
        response = self._client.get(MODELS_URL)
        response.raise_for_status()
        return {m["id"] for m in response.json()["data"]}

    def chat_completion(self, message: str, model: str) -> str:
        return self._complete(message, model)[0]

    def _complete(self, message: str, model: str) -> tuple[str, dict]:
        """(reply, usage). Raises CutOff if max_tokens stopped the reply."""
        response = self._client.post(
            CHAT_URL, json={"model": model, "messages": [{"role": "user", "content": message}],
                            "max_tokens": self.config.max_tokens})
        response.raise_for_status()
        data = response.json()
        choice = data["choices"][0]
        if choice.get("finish_reason") == "length":
            raise CutOff
        return choice["message"]["content"], data.get("usage") or {}

    def batch_chat_completions(self, messages: list[str], model: str,
                               max_workers: int | None = None) -> list[tuple[int, str, str | None]]:
        """Send every message to `model`, `max_workers` at a time. Returns
        (index, message, reply) in input order; reply is None when the request
        failed after retries.

        429 and 529 (rate limited, overloaded) and connection errors are
        retried with exponential backoff. Other HTTP errors are not: a 402
        (the in-flight requests' worst-case cost exceeds the balance) fails
        straight away, and the caller retries with fewer workers."""
        workers = self.config.max_workers if max_workers is None else max_workers
        stats = BatchStats(total=len(messages))
        lock = threading.Lock()
        backoff_until = 0.0
        tokens: list[tuple[int, int]] = []  # (output, reasoning) per reply

        def send(index: int, message: str) -> tuple[int, str, str | None]:
            nonlocal backoff_until
            for attempt in range(self.config.max_retries + 1):
                with lock:
                    wait = backoff_until - time.time()
                if wait > 0:
                    time.sleep(wait)
                sleep = min(self.config.initial_backoff * 2 ** attempt + random.uniform(0, 1),
                            self.config.max_backoff)
                last = attempt == self.config.max_retries
                try:
                    reply, usage = self._complete(message, model)
                    with lock:
                        tokens.append((usage.get("completion_tokens") or 0,
                                       (usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0))
                    return index, message, reply
                except CutOff:
                    say(f"  x message {index} was cut off at max_tokens={self.config.max_tokens}; not stored")
                    return index, message, None
                except httpx.HTTPStatusError as e:
                    code = e.response.status_code
                    if code not in (429, 529) or last:
                        say(f"  x HTTP {code} for message {index}")
                        return index, message, None
                    with lock:
                        stats.rate_limited += 1
                        retry_after = float(e.response.headers.get("Retry-After", self.config.initial_backoff))
                        backoff_until = time.time() + retry_after
                except (httpx.TimeoutException, httpx.HTTPError) as e:
                    if last:
                        say(f"  x {type(e).__name__} for message {index} after {attempt} retries")
                        return index, message, None
                except Exception as e:
                    say(f"  x unexpected error for message {index}: {e}")
                    return index, message, None
                stats.retries += 1
                time.sleep(sleep)
            return index, message, None

        report = ProgressReport(model, len(messages))
        results = []

        def record(result):
            results.append(result)
            if result[2] is None:
                stats.failed += 1
            else:
                stats.completed += 1
            report.tick(stats)

        if workers == 0:
            for i, m in enumerate(messages):
                record(send(i, m))
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                for future in as_completed([pool.submit(send, i, m) for i, m in enumerate(messages)]):
                    record(future.result())
        if stats.rate_limited:
            say(f"  rate limited {stats.rate_limited} times, {stats.retries} retries")
        if tokens:
            out = sorted(t[0] for t in tokens)
            say(f"  tokens per reply ({model}): output median {out[len(out) // 2]}, most {out[-1]}; "
                f"reasoning most {max(t[1] for t in tokens)}; cap {self.config.max_tokens}")
        return sorted(results, key=lambda r: r[0])
