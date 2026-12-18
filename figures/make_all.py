"""Rebuild every blog figure into figures/out/ (PNG and interactive HTML).

    uv run python figures/make_all.py

Blog section -> script:
  Results                results_breakdown.py, fully_commits.py
  What do they prefer?   specific_preferences.py
  Costs                  cost.py
  Scaling trends         scaling_trends.py
"""

import cost
import fully_commits
import results_breakdown
import scaling_trends
import specific_preferences
from style import answers, save

if __name__ == "__main__":
    rows = answers()
    for module in (results_breakdown, fully_commits, specific_preferences, cost, scaling_trends):
        save(module.figures(rows))
