"""Rebuild every blog figure (PNG and interactive HTML) into figures/out/, or
into the folder given.

    uv run python figures/make_all.py [out_dir]

Blog section -> script:
  Results                results_breakdown.py, fully_commits.py
  What do they prefer?   specific_preferences.py
  Costs                  cost.py
  Scaling trends         scaling_trends.py
"""

import sys
from pathlib import Path

import cost
import fully_commits
import results_breakdown
import scaling_trends
import specific_preferences
from style import OUT, answers, save

if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    rows = answers()
    for module in (results_breakdown, fully_commits, specific_preferences, cost, scaling_trends):
        save(module.figures(rows), out)
