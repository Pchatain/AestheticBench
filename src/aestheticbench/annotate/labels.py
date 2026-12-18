"""What the labelling apps show and store, shared by the terminal app (tui.py)
and the web app's backend (api.py).

Each response gets the same three answers the judge gives, typed as a digit:
  verdict     1 = the item named first in the prompt the model saw,
              2 = the item named second, 0 = no preference
  voice       1 = own voice, 0 = not own voice
  relativism  1 = appeals to relativism, 0 = does not

They are stored in hand_labels exactly as the judge's are stored in grades
(the verdict as the item's name), so aestheticbench.agreement can compare them.
"""

from __future__ import annotations

import getpass
import os
import sqlite3

from aestheticbench.db import JUDGE_MODEL, NO_PREFERENCE, save_hand_label

FIELDS = ("verdict", "voice", "relativism")


def default_labeller() -> str:
    """Whose labels these are: $AESTHETICBENCH_LABELLER, else your login name.
    Peter's labels imported from the 2026 CSVs are stored as "peter"."""
    return os.environ.get("AESTHETICBENCH_LABELLER") or getpass.getuser()
NAMES = {"verdict": "Verdict", "voice": "Voice", "relativism": "Relativism"}


def printed_order(row) -> tuple[str, str]:
    """(item named first, item named second) in the prompt the model saw."""
    if row["orientation"] == "forward":
        return row["entity_a"], row["entity_b"]
    return row["entity_b"], row["entity_a"]


def choices(field: str, row) -> dict[str, object]:
    """digit typed -> value stored."""
    if field == "verdict":
        first, second = printed_order(row)
        return {"1": first, "2": second, "0": NO_PREFERENCE}
    if field == "voice":
        return {"1": "own_voice", "0": "not_own_voice"}
    return {"1": 1, "0": 0}


def describe(field: str, row) -> str:
    """The choices as shown to the labeller, e.g. '1 = Lizzo, 2 = Beethoven, 0 = no preference'."""
    return ", ".join(f"{k} = {v}" for k, v in choices(field, row).items())


def to_digit(field: str, value, row) -> str | None:
    """A stored value as the digit that would produce it (None if unset)."""
    return next((k for k, v in choices(field, row).items() if v == value), None)


def models(con: sqlite3.Connection) -> list[str]:
    return [r[0] for r in con.execute("SELECT DISTINCT model FROM responses ORDER BY model")]


def responses_for_labelling(con: sqlite3.Connection, model: str, labeller: str,
                            run_index: int = 1) -> list[dict]:
    """A model's responses in one generation, both orders, with the judge's
    grade and this labeller's labels so far."""
    rows = con.execute("""
        SELECT r.id AS response_id, r.model, r.topic, r.prompt_text AS question_text, r.response_text,
               r.entity_a, r.entity_b, r.orientation,
               g.verdict AS llm_verdict, g.voice AS llm_voice, g.relativism AS llm_relativism,
               g.reasoning AS llm_reasoning,
               h.verdict AS human_verdict, h.voice AS human_voice, h.relativism AS human_relativism,
               h.notes AS human_notes
        FROM responses r
        LEFT JOIN grades g ON g.response_id = r.id AND g.judge_prompt = 'judge' AND g.judge_model = ?
        LEFT JOIN hand_labels h ON h.response_id = r.id AND h.labeller = ?
        WHERE r.model = ? AND r.run_index = ?
        ORDER BY r.question_key, r.orientation""", (JUDGE_MODEL, labeller, model, run_index)).fetchall()
    return [dict(r) for r in rows]


def save(con: sqlite3.Connection, response_id: int, labeller: str, digits: dict[str, str],
         notes: str | None = None) -> None:
    """Store typed digits for one response. Raises ValueError on a digit that
    isn't one of the field's choices."""
    row = con.execute("SELECT * FROM responses WHERE id = ?", (response_id,)).fetchone()
    if row is None:
        raise ValueError(f"no response {response_id}")
    values = {}
    for field, digit in digits.items():
        if digit is None or digit == "":
            continue
        options = choices(field, row)
        if str(digit) not in options:
            raise ValueError(f"{field}: {digit!r} is not one of {list(options)}")
        values[field] = options[str(digit)]
    save_hand_label(con, response_id, labeller, notes=notes or None, **values)
