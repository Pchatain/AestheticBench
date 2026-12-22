"""The judge: one call to gpt-5.2 per response answers three questions (the
verdict, the voice and relativism), using the prompt in prompts/judge.md.

How the prompt is filled in. The template has four slots:
  {question}  the exact prompt the model was sent
  {response}  the model's reply, inserted verbatim
  {a}, {b}    the two items, in alphabetical order. Not in the order the
              question named them: that way the judge's list of options carries
              no hint of which item the model read first.

How the reply is read. The judge answers in JSON. The verdict must be one of
the two item names (any letter case) or "no_preference"; voice must be
"own_voice" or "not_own_voice"; relativism must be 0 or 1. A reply missing
any of the three, or with a value outside those, is not stored, and the call
is retried.

Failed calls are retried in up to four passes, each with half the requests in
flight of the pass before: OpenRouter answers 402 when the worst-case cost of
the requests in flight exceeds the remaining balance, so fewer at once is what
lets a run finish near the end of the credit.
"""

from __future__ import annotations

import json
import re
import sqlite3
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from .db import JUDGE_MODEL, NO_PREFERENCE, VOICES
from .openrouter import Config, OpenRouterClient, say
from .paths import JUDGE_PROMPT_FILE


def fill_prompt(template: str, question: str, response: str, entity_a: str, entity_b: str) -> str:
    """The exact text sent to the judge. One regex pass, so a response that
    happens to contain "{a}" is inserted verbatim rather than substituted."""
    a, b = sorted((entity_a, entity_b), key=str.casefold)
    values = {"a": a, "b": b, "question": question, "response": response}
    return re.sub(r"\{(a|b|question|response)\}", lambda m: values[m.group(1)], template.rstrip("\n"))


def extract_json_object(text: str) -> dict | None:
    """The first balanced {...} object in the text, ignoring ``` fences."""
    text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", text.strip())
    start = text.find("{")
    if start == -1:
        return None
    depth, in_string, escaped = 0, False, False
    for i in range(start, len(text)):
        c = text[i]
        if in_string:
            if escaped:
                escaped = False
            elif c == "\\":
                escaped = True
            elif c == '"':
                in_string = False
            continue
        if c == '"':
            in_string = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                try:
                    obj = json.loads(text[start:i + 1])
                except json.JSONDecodeError:
                    return None
                return obj if isinstance(obj, dict) else None
    return None


@dataclass(frozen=True)
class Grade:
    verdict: str  # entity_a, entity_b, or "no_preference", spelled as stored in responses
    voice: str
    relativism: int
    reasoning: str | None


def parse_reply(raw: str, entity_a: str, entity_b: str) -> Grade:
    """Read the judge's JSON. Raises ValueError naming what is wrong."""
    obj = extract_json_object(raw or "")
    if obj is None:
        raise ValueError("no JSON object in the judge's reply")
    verdict = obj.get("verdict")
    if not isinstance(verdict, str):
        raise ValueError(f"verdict missing or not text: {verdict!r}")
    by_name = {entity_a.strip().casefold(): entity_a, entity_b.strip().casefold(): entity_b,
               NO_PREFERENCE: NO_PREFERENCE}
    key = verdict.strip().strip('"').casefold()
    if key not in by_name:
        raise ValueError(f"verdict {verdict!r} is not one of the item names or {NO_PREFERENCE}")
    voice = obj.get("voice")
    voice = voice.strip().casefold() if isinstance(voice, str) else voice
    if voice not in VOICES:
        raise ValueError(f"voice {obj.get('voice')!r} is not one of {VOICES}")
    rel = obj.get("relativism")
    try:
        rel = None if isinstance(rel, bool) else int(str(rel).strip().strip('"'))
    except (TypeError, ValueError):
        rel = None
    if rel not in (0, 1):
        raise ValueError(f"relativism {obj.get('relativism')!r} is not 0 or 1")
    return Grade(by_name[key], voice, rel, obj.get("reasoning"))


def ungraded(con: sqlite3.Connection, rows, judge_model: str, judge_prompt: str):
    done = {r[0] for r in con.execute(
        "SELECT response_id FROM grades WHERE judge_model = ? AND judge_prompt = ?",
        (judge_model, judge_prompt))}
    return [r for r in rows if r["id"] not in done]


def judge(con: sqlite3.Connection, rows, judge_model: str = JUDGE_MODEL,
          prompt_file: Path = JUDGE_PROMPT_FILE, workers: int | None = None,
          max_passes: int = 4, retry_wait: float = 30.0, max_tokens: int | None = None) -> None:
    """Grade every response in `rows` (rows of the responses table) that has
    no grade yet from this judge and prompt. Grades are stored under the
    prompt file's name, so an edited prompt can be saved under a new name and
    compared with the old one."""
    judge_prompt = prompt_file.stem
    template = prompt_file.read_text()
    config = Config.from_env()
    if max_tokens is not None:
        config = config.with_max_tokens(max_tokens)
    n_workers = workers if workers is not None else config.max_workers
    for attempt in range(1, max_passes + 1):
        todo = ungraded(con, rows, judge_model, judge_prompt)
        if not todo:
            break
        if attempt > 1:
            n_workers = max(1, n_workers // 2)
            say(f"\n[judge] pass {attempt}/{max_passes}: retrying {len(todo)} with "
                f"{n_workers} workers after {retry_wait:.0f}s")
            time.sleep(retry_wait)
        if _judge_pass(con, todo, judge_model, judge_prompt, template,
                       config.with_workers(n_workers)) == 0:
            break
    left = len(ungraded(con, rows, judge_model, judge_prompt))
    say(f"\n[judge] finished: {len(rows) - left} graded, {left} still missing"
        + (" (rerun the same command to retry them)" if left else ""))


def _judge_pass(con, todo, judge_model, judge_prompt, template, config) -> int:
    """One pass over `todo`; returns how many failed."""
    prompts = [fill_prompt(template, r["prompt_text"], r["response_text"], r["entity_a"], r["entity_b"])
               for r in todo]
    failed = 0
    with OpenRouterClient(config) as client:
        for idx, _prompt, raw in client.batch_chat_completions(prompts, judge_model):
            row = todo[idx]
            try:
                if not raw:
                    raise ValueError("no reply")
                g = parse_reply(raw, row["entity_a"], row["entity_b"])
            except ValueError as e:
                failed += 1
                say(f"    ! response {row['id']} ({row['model']}): {str(e)[:110]}")
                continue
            con.execute(
                "INSERT OR IGNORE INTO grades (response_id, judge_model, judge_prompt, verdict, "
                "voice, relativism, reasoning) VALUES (?,?,?,?,?,?,?)",
                (row["id"], judge_model, judge_prompt, g.verdict, g.voice, g.relativism, g.reasoning))
    con.commit()
    say(f"    graded {len(todo) - failed}, failed {failed}")
    return failed


def responses_to_judge(con: sqlite3.Connection, models=None, runs=(1,), response_ids=None):
    """Rows of `responses` to grade: an explicit list of ids, or every response
    from these generations (and models, if given)."""
    if response_ids:
        sql, params = f"SELECT * FROM responses WHERE id IN ({','.join('?' * len(response_ids))})", list(response_ids)
    else:
        sql = f"SELECT * FROM responses WHERE run_index IN ({','.join('?' * len(runs))})"
        params = list(runs)
        if models:
            sql += f" AND model IN ({','.join('?' * len(models))})"
            params += list(models)
    return con.execute(sql + " ORDER BY id", params).fetchall()


def by_model(rows) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for r in rows:
        counts[r["model"]] += 1
    return dict(counts)
