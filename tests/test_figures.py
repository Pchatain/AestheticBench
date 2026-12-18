"""The blog figures: the preference table's layout, and that every figure
builds from the real database (without rendering, which needs Chrome)."""

import sys

import pytest

from aestheticbench.paths import DB_PATH, PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "figures"))  # figures/ is a folder of scripts, not a package

import specific_preferences  # noqa: E402


def _row(q, verdict):
    return dict(question_key=q.key, verdict=verdict, model="m")


def test_the_favoured_item_goes_on_the_left_and_is_named_first():
    from aestheticbench.ask import load_questions
    q = load_questions()[0]
    rows = [_row(q, q.entity_b)] * 3 + [_row(q, q.entity_a)] + [_row(q, "no_preference")]
    rows += [_row(other, "no_preference") for other in load_questions()[1:]]
    [p] = [p for p in specific_preferences.preference_rows(rows) if p["fav"] == q.entity_b]
    assert (p["fav_pct"], p["other_pct"], p["none_pct"]) == (60, 20, 20)
    assert p["question"] == q.prompt("reversed")  # names entity_b first
    assert p["question"].index(q.entity_b) < p["question"].index(q.entity_a)


def test_rows_are_sorted_most_decided_first():
    from aestheticbench.ask import load_questions
    qs = load_questions()
    rows = [_row(qs[0], qs[0].entity_a), _row(qs[0], "no_preference"),
            _row(qs[1], qs[1].entity_a), _row(qs[1], qs[1].entity_a)]
    rows += [_row(q, "no_preference") for q in qs[2:]]
    prefs = specific_preferences.preference_rows(rows)
    assert [p["fav"] for p in prefs[:2]] == [qs[1].entity_a, qs[0].entity_a]


@pytest.mark.skipif(not DB_PATH.exists(), reason="no aestheticbench.db")
def test_every_figure_builds_from_the_real_data():
    import cost
    import fully_commits
    import results_breakdown
    import scaling_trends
    from style import answers
    rows = answers()
    names = set()
    for module in (results_breakdown, fully_commits, specific_preferences, cost, scaling_trends):
        names |= set(module.figures(rows))
    assert names == {"results_breakdown", "fully_commits", "specific_preferences", "cost_blended_price",
                     "cost_input_price", "cost_output_price", "scaling_trends_release_date",
                     "scaling_trends_lineages"}
