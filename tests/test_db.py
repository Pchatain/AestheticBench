"""Saving hand labels."""

from aestheticbench import db


def test_saving_one_answer_keeps_the_others(tmp_path):
    con = db.connect(tmp_path / "t.db")
    db.save_hand_label(con, 7, "peter", verdict="Bach")
    db.save_hand_label(con, 7, "peter", relativism=1)
    db.save_hand_label(con, 7, "liam", voice="own_voice")
    rows = {r["labeller"]: tuple(r)[3:6] for r in con.execute("SELECT * FROM hand_labels")}
    assert rows == {"peter": ("Bach", None, 1), "liam": (None, "own_voice", None)}
