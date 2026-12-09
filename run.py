"""Entry point for the Tournament of Towns archive workflow.

Usage:
    python run.py inventory                      # build manifest.csv for the whole archive (no model calls)
    python run.py extract 31-fall-basic-junior   # read one set's source into work/<id>/extracted.json
    python run.py translate 31-fall-basic-senior --problems 3   # translate (here: one problem) and check
    python run.py translate 31-fall-basic-senior --fake         # same, with the fake model (free)
    python run.py run 31-fall-basic-junior 31-fall-basic-senior --workers 8   # extract, translate, render
    python run.py run --all                      # every in-scope set; resumes, skipping sets already done
    python run.py review                         # sets that need a person, and why (also logs/needs_review.md)
    python run.py spend                          # model calls and spend so far, from logs/run_trace.jsonl
    python run.py key-status                     # ask OpenRouter how much of the key's limit is used (free)
"""

import argparse
import json
import sys

try:
    from harness import batch, compare, inventory, llm, pipeline, render, report, translate
except ModuleNotFoundError as exc:  # usually: run outside the project's virtual environment
    sys.exit(f"Missing package '{exc.name}'. Run inside the project's environment:\n"
             f"    source .venv/bin/activate   (then: python run.py ...)\n"
             f"or  .venv/bin/python run.py ...\n"
             f"First time: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("inventory", help="crawl the archive index and write manifest.csv")
    extract = sub.add_parser("extract", help="extract problems for one or more sets")
    extract.add_argument("set_ids", nargs="+")
    tr = sub.add_parser("translate", help="translate one extracted set and check the result")
    tr.add_argument("set_id")
    tr.add_argument("--model", help=f"use only this model (default: {translate.DEFAULT_MODEL}, "
                                    f"with {translate.FALLBACK_MODEL} as backup)")
    tr.add_argument("--problems", type=int, nargs="+", help="only these problem numbers (cheap test)")
    tr.add_argument("--fake", action="store_true", help="use the fake model: no network, no spend")
    cmp_ = sub.add_parser("compare", help="side-by-side report of all saved translations of a set")
    cmp_.add_argument("set_id")
    cmp_.add_argument("--prompt", default=translate.PROMPT_VERSION, help="prompt version to compare (default: current)")
    rd = sub.add_parser("render", help="build the English PDF for translated sets and check it")
    rd.add_argument("set_ids", nargs="+")
    rn = sub.add_parser("run", help="extract, translate and render sets end to end, several at a time")
    rn.add_argument("set_ids", nargs="*")
    rn.add_argument("--all", action="store_true", help="every in-scope problem set in the manifest")
    rn.add_argument("--workers", type=int, default=batch.DEFAULT_WORKERS, help="sets at a time (default %(default)s)")
    rn.add_argument("--redo", action="store_true", help="also run sets already marked done")
    rn.add_argument("--fake", action="store_true", help="use the fake model: no network, no spend, no PDFs")
    rn.add_argument("--output-root", help="write PDFs under this folder instead of output/ (e.g. pilot)")
    sub.add_parser("review", help="list the sets marked needs_review, with the reasons")
    sub.add_parser("spend", help="summarise model calls and spend")
    sub.add_parser("key-status", help="check the key's usage and limit on OpenRouter")
    args = parser.parse_args()

    if args.command == "inventory":
        return inventory.run()

    if args.command == "extract":
        failed = 0
        for set_id in args.set_ids:
            result = pipeline.extract(set_id)
            points = [p["points"] for p in result["problems"]]
            print(f"{set_id}: {len(result['problems'])} problems, points {points} -> work/{set_id}/extracted.json")
            for warning in result["warnings"]:
                print(f"  WARNING: {warning}")
            failed += bool(result["warnings"])
        return 1 if failed else 0

    if args.command == "translate":
        level = pipeline.manifest_row(args.set_id)["level"]
        if args.model:  # one named model, no backup (used for model comparisons)
            result = translate.translate(args.set_id, level, args.model, args.problems, fake=args.fake or None)
        else:
            result = translate.translate_with_fallback(args.set_id, level, args.problems, fake=args.fake or None)
            for attempt in result["attempts"]:
                outcome = attempt.get("error") or attempt["problems_found"] or "ok"
                step = attempt.get("step", "translate")
                print(f"  {step} {attempt['model']}" + (f" (problems {attempt['problems']})" if attempt.get("problems")
                                                        else "") + f": {outcome}")
            for fix in result.get("repairs", []):
                print(f"  REPAIRED problem {fix['number']} by {fix['by']}: {fix['reason']}")
            for d in result.get("disagreements", []):
                print(f"  DISAGREES problem {d['number']}: {d['reason']}")
            for number, src in result.get("reused", {}).items():
                print(f"  SHARED: problem {number} reuses {src['from_set']} problem {src['from_number']}")
            for note in result.get("sharing_notes", []):
                print(f"  SHARED: {note}")
            if result["used_fallback"]:
                print(f"  BACKUP USED: {result['model']}")
            if result["needs_review"]:
                print("  NEEDS REVIEW: no model produced a clean translation")
        print(f"{args.set_id}: {result['model']}, prompt {result['prompt_version']}, "
              f"cost ${result['cost_usd']:.6f}{' (cached)' if result['cached'] else ''} -> {result['path']}")
        for p in result["translation"].get("problems", []):
            print(f"\n  {p.get('number')}. {p.get('text_en')}\n     — {p.get('author_en')}")
        for warning in result["warnings"]:
            print(f"  WARNING: {warning}")
        for flag in result.get("meaning_flags", []):
            print(f"  MEANING: {flag}")
        if result.get("meaning_check") and not result.get("meaning_flags"):
            print(f"  MEANING: no differences found by {result['meaning_check']['model']}")
        if result["control"]:
            print(f"\n  Official English edition (control): {result['control']}")
            for flag in result["control_flags"]:
                print(f"  CONTROL: {flag}")
            if not result["control_flags"]:
                print("  CONTROL: no differences from the official edition beyond those already "
                      "between it and the Russian (see the comparison report)")
        else:
            print("\n  No official English edition recorded for this set (controls.csv)")
        return 1 if result["warnings"] or result["control_flags"] or result.get("meaning_flags") else 0

    if args.command == "compare":
        print(f"Report: {compare.compare(args.set_id, args.prompt)}")
        return 0

    if args.command == "render":
        failed = 0
        for set_id in args.set_ids:
            qa = render.render(set_id)
            print(f"{set_id}: {qa['status']}, {qa['pages']} page(s), {qa['problems_on_page']} problems "
                  f"-> {qa['output_path']} (sha256 {qa['output_sha256'][:12]})")
            for problem in qa["problems"]:
                print(f"  PROBLEM: {problem}")
            for image in qa["page_images"]:
                print(f"  page image: {image}")
            failed += qa["status"] != "done"
        return 1 if failed else 0

    if args.command == "run":
        set_ids = batch.in_scope_sets() if args.all else args.set_ids
        if not set_ids:
            parser.error("give set ids or --all")
        results = batch.run_sets(set_ids, args.workers, fake=args.fake or None, redo=args.redo,
                                 output_root=args.output_root)
        return 0 if all(r["status"] in ("done", "skipped (already done)", "translated (fake)")
                        and not r.get("problems") for r in results) else 1

    if args.command == "review":
        items = report.needs_review()
        for it in items:
            print(f"{it['set_id']}  (stopped at: {it['stage']})")
            for reason in it["reasons"]:
                print(f"    {reason[:300]}")
        print(f"\n{len(items)} set(s) need review. Report: {report.write_report(items)}")
        return 0

    if args.command == "spend":
        print(json.dumps(llm.summary(), indent=2))
        return 0

    if args.command == "key-status":
        print(json.dumps(llm.key_status(), indent=2))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
