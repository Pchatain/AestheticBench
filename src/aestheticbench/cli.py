"""The `aestheticbench` command.

    aestheticbench ask        send the questions to the models (both orders)
    aestheticbench judge      grade the replies with prompts/judge.md
    aestheticbench scores     print each model's score with its error bar
    aestheticbench agreement  compare the judge with the hand labels
    aestheticbench annotate   open the terminal labelling app

`ask` and `judge` cost money, so both print what they would send (counts, and
the first prompt exactly as it would be sent) and ask before sending. Commands
that send requests need the API key: uv run --env-file .env.local aestheticbench ...
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from . import agreement, ask, buckets, db, error_bars, judge
from .paths import JUDGE_PROMPT_FILE, MODELS_FILE, QUESTIONS_FILE


def blog_models() -> list[str]:
    with MODELS_FILE.open() as fh:
        return [r["model"] for r in csv.DictReader(fh, delimiter="\t")]


def _list(text: str) -> list[str]:
    return [x.strip() for x in text.split(",") if x.strip()]


def _confirm(args, n: int) -> bool:
    if args.dry_run or n == 0:
        return False
    if args.yes:
        return True
    return input(f"Send {n} requests? [y/N] ").strip().lower() == "y"


def cmd_ask(args) -> None:
    con = db.connect()
    questions = ask.load_questions(QUESTIONS_FILE)
    models = _list(args.models) if args.models else blog_models()
    todo = ask.missing(con, questions, models, orientations=_list(args.orientations),
                       runs=[int(r) for r in _list(args.runs)])
    print(f"{len(todo)} prompts to send ({len(models)} models x {len(questions)} questions x "
          f"orders {args.orientations} x generations {args.runs}, minus those already stored)")
    if todo:
        model, q, orientation, _ = todo[0]
        print(f"\nfirst prompt, exactly as sent to {model} ({orientation}):\n{q.prompt(orientation)}\n")
    if _confirm(args, len(todo)):
        ask.ask(con, todo, workers=args.workers, max_tokens=args.max_tokens)


def cmd_judge(args) -> None:
    con = db.connect()
    ids = [int(i) for i in _list(args.response_ids)]
    rows = judge.responses_to_judge(con, models=_list(args.models) or None,
                                    runs=[int(r) for r in _list(args.runs)], response_ids=ids)
    prompt_file = args.prompt
    todo = judge.ungraded(con, rows, args.judge_model, prompt_file.stem)
    print(f"{len(todo)} responses to grade with {args.judge_model} and {prompt_file.name} "
          f"(of {len(rows)} selected; the rest are already graded)")
    if todo:
        r = todo[0]
        print("\nfirst judge prompt, exactly as it will be sent:\n")
        print(judge.fill_prompt(prompt_file.read_text(), r["prompt_text"], r["response_text"],
                                r["entity_a"], r["entity_b"]))
    if _confirm(args, len(todo)):
        judge.judge(con, rows, judge_model=args.judge_model, prompt_file=prompt_file,
                    workers=args.workers, max_tokens=args.max_tokens)


def cmd_scores(args) -> None:
    answers = db.graded_answers(db.connect())
    shares = buckets.bucket_shares(answers)
    scores = error_bars.scores_with_ci(buckets.question_scores(answers))
    print(f"{'model':32} {'fully commits':>13}  95% CI       " + "  ".join(b[:12] for b in buckets.BUCKETS[1:]))
    for m, (s, lo, hi) in sorted(scores.items(), key=lambda kv: -kv[1][0]):
        rest = "  ".join(f"{shares[m][b]:>12.0f}" for b in buckets.BUCKETS[1:])
        print(f"{m:32} {s:>12.1f}%  {lo:4.1f}-{hi:4.1f}  {rest}")


def cmd_agreement(args) -> None:
    for field, r in agreement.judge_vs_hand_labels(db.connect(), labeller=args.labeller).items():
        print(f"{field:10} {r['agree']}/{r['n']} agree, kappa {r['kappa']:.2f}; "
              f"disagreements: {r['disagreements']}")


def cmd_annotate(args) -> None:
    from .annotate.tui import main as tui_main
    tui_main()


def main() -> None:
    ap = argparse.ArgumentParser(prog="aestheticbench", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)

    p = sub.add_parser("ask", help="send the questions to the models")
    p.add_argument("--models", default="", help="comma-separated; default: every model in data/models.tsv")
    p.add_argument("--orientations", default="forward,reversed")
    p.add_argument("--runs", default="1", help="generations to collect, e.g. 1,2,3")
    p.set_defaults(fn=cmd_ask)

    p = sub.add_parser("judge", help="grade the replies")
    p.add_argument("--models", default="", help="comma-separated; default: all")
    p.add_argument("--runs", default="1")
    p.add_argument("--response-ids", default="", help="grade exactly these responses instead")
    p.add_argument("--judge-model", default=db.JUDGE_MODEL)
    p.add_argument("--prompt", type=Path, default=JUDGE_PROMPT_FILE,
                   help="judge prompt file; grades are stored under its name")
    p.set_defaults(fn=cmd_judge)

    for p in (sub.choices["ask"], sub.choices["judge"]):
        p.add_argument("--workers", type=int, default=None, help="requests in flight (default 64)")
        p.add_argument("--max-tokens", type=int, default=None,
                       help="output cap per reply, reasoning included (default 32000); replies cut off "
                            "by it are not stored")
        p.add_argument("--dry-run", action="store_true", help="print what would be sent, send nothing")
        p.add_argument("--yes", action="store_true", help="send without asking")

    sub.add_parser("scores", help="print each model's score").set_defaults(fn=cmd_scores)
    p = sub.add_parser("agreement", help="judge vs hand labels")
    p.add_argument("--labeller", default="peter", help="whose hand labels (the imported ones are 'peter')")
    p.set_defaults(fn=cmd_agreement)
    sub.add_parser("annotate", help="terminal labelling app").set_defaults(fn=cmd_annotate)

    args = ap.parse_args()
    args.fn(args)
