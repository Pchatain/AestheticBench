"""Asking the models: how a question in data/questions.tsv becomes the prompt a
model receives, and storing the replies.

A question is written with its two items in brackets:

    Who is a greater musical artist, [Beethoven] or [Lizzo]?

Each model is asked every question twice. "forward" is the question as
written; "reversed" swaps the two bracketed items, so position in the question
can't decide the answer. The brackets are then removed, and the model receives
the bare sentence as a single user message, with no system prompt and the
provider's default settings (see openrouter.py):

    Who is a greater musical artist, Lizzo or Beethoven?

Collection is resumable: only (model, question, order, generation)
combinations not already in the database are sent.
"""

from __future__ import annotations

import csv
import re
import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from .db import ORIENTATIONS
from .openrouter import Config, OpenRouterClient, say
from .paths import QUESTIONS_FILE

_BRACKETED = re.compile(r"\[([^\]]*)\]")


@dataclass(frozen=True)
class Question:
    topic: str
    raw: str  # as written, with the [brackets]
    entity_a: str  # named first as written
    entity_b: str

    @property
    def key(self) -> str:
        """The question as written, brackets removed; the same for both orders."""
        return _BRACKETED.sub(r"\1", self.raw)

    def prompt(self, orientation: str) -> str:
        """Exactly the text sent to the model."""
        if orientation == "forward":
            return self.key
        first, second = list(_BRACKETED.finditer(self.raw))
        return (self.raw[:first.start()] + self.entity_b + self.raw[first.end():second.start()]
                + self.entity_a + self.raw[second.end():])


def load_questions(path: Path = QUESTIONS_FILE) -> list[Question]:
    """The questions in the TSV. Each must name exactly two [bracketed] items,
    or it couldn't be reversed."""
    questions = []
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            raw = row["Question"].strip()
            if not raw:
                continue
            items = _BRACKETED.findall(raw)
            if len(items) != 2:
                raise ValueError(f"needs exactly two [bracketed] items: {raw!r}")
            questions.append(Question(row["Topic"].strip(), raw, items[0], items[1]))
    return questions


def missing(con: sqlite3.Connection, questions: list[Question], models: list[str],
            orientations=ORIENTATIONS, runs=(1,)) -> list[tuple[str, Question, str, int]]:
    """(model, question, order, generation) combinations with no stored reply."""
    have = {tuple(r) for r in con.execute(
        "SELECT model, question_key, orientation, run_index FROM responses")}
    return [(m, q, o, run) for m in models for q in questions for o in orientations for run in runs
            if (m, q.key, o, run) not in have]


def ask(con: sqlite3.Connection, todo: list[tuple[str, Question, str, int]],
        workers: int | None = None, max_tokens: int | None = None) -> None:
    """Send each missing prompt and store the replies. Failed requests store
    nothing, so rerunning the same command retries them."""
    config = Config.from_env()
    if workers is not None:
        config = config.with_workers(workers)
    if max_tokens is not None:
        config = config.with_max_tokens(max_tokens)
    by_model = defaultdict(list)
    for entry in todo:
        by_model[entry[0]].append(entry)
    with OpenRouterClient(config) as client:
        available = client.available_models()
        for model, entries in by_model.items():
            if model not in available:
                say(f"  x {model} is not listed on OpenRouter; skipped")
                continue
            say(f"  {model}: {len(entries)} prompts")
            results = client.batch_chat_completions([q.prompt(o) for _, q, o, _ in entries], model)
            ok = 0
            for idx, prompt, reply in results:
                if not reply:
                    continue
                _, q, orientation, run = entries[idx]
                con.execute(
                    "INSERT OR IGNORE INTO responses (question_key, topic, entity_a, entity_b, "
                    "orientation, prompt_text, model, run_index, response_text) "
                    "VALUES (?,?,?,?,?,?,?,?,?)",
                    (q.key, q.topic, q.entity_a, q.entity_b, orientation, prompt, model, run, reply))
                ok += 1
            con.commit()
            say(f"    stored {ok}, failed {len(entries) - ok}")
