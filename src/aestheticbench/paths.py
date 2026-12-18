"""Every filesystem location the code uses, in one place.

Nothing else computes a path from ``__file__``. ``AESTHETICBENCH_DB`` moves the
database, which the tests use to point at a temporary one.
"""

import os
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent  # src/aestheticbench
PROJECT_ROOT = PACKAGE_DIR.parents[1]

# Inputs
QUESTIONS_FILE = PROJECT_ROOT / "data" / "questions.tsv"  # the 51 questions
MODELS_FILE = PROJECT_ROOT / "data" / "models.tsv"  # models, release dates, prices
JUDGE_PROMPT_FILE = PROJECT_ROOT / "prompts" / "judge.md"  # the prompt quoted in the blog

# State
DB_PATH = Path(os.environ.get("AESTHETICBENCH_DB", PROJECT_ROOT / "aestheticbench.db"))

# The annotation TUI and its remote-control route talk through two files.
ANNOTATOR_STATE_FILE = PROJECT_ROOT / ".annotator_state.json"
ANNOTATOR_COMMAND_FILE = PROJECT_ROOT / ".annotator_commands.json"
