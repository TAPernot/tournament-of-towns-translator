"""Run many sets end to end (extract, translate, render), several at a time.

Each set is processed exactly as `run.py extract / translate / render` would, so
the PDFs are the same whatever the number of workers. Only the order of lines in
logs/run_trace.jsonl changes.

Figures are copied from the Russian source at extraction (figures.py); no model call.

Order: all junior sets first, then the rest, so a senior set can reuse the English
of problems it shares with its junior paper (shared.py) instead of translating
them again.

Safety:
  - model calls reserve their worst-case cost under a lock (llm.py), so parallel
    calls can't together pass the budget limit
  - a budget stop ends the whole batch: sets not yet started are skipped
  - one set failing doesn't stop the others; it is reported and left for a re-run
  - sets already `done` in the manifest are skipped unless redo=True, so an
    interrupted batch resumes where it stopped
"""

from __future__ import annotations

import csv
import json
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from harness import llm, pipeline, render, translate
from harness.inventory import MANIFEST_PATH
from harness.pipeline import WORK_DIR

DEFAULT_WORKERS = 8
_PRINT = threading.Lock()


def say(message: str) -> None:
    with _PRINT:
        print(message, flush=True)


def in_scope_sets() -> list[str]:
    with MANIFEST_PATH.open(encoding="utf-8") as f:
        return [r["id"] for r in csv.DictReader(f) if r["kind"] == "problem_set" and r["scope"] == "in_scope"]


def run_set(set_id: str, fake: bool | None = None, output_root: str | None = None) -> dict:
    """Extract (if not done), translate with backup and repair, render. Returns a summary."""
    started = time.time()
    row = pipeline.manifest_row(set_id)
    path = WORK_DIR / set_id / "extracted.json"
    extracted = json.loads(path.read_text(encoding="utf-8")) if path.exists() else pipeline.extract(set_id)
    # Checked every time, also when extraction was done earlier.
    # Formula fragments in PDF text are expected: the model gets the page image and the
    # meaning check reads it too. Anything else (missing points, authors, numbering) stops here.
    # Figures are reported at render, after the text has been translated and checked.
    blocking = [w for w in extracted["warnings"] if "layout fragments" not in w and not w.startswith("figure:")]
    if blocking:
        # Recorded in the manifest too, so a set stopped here can't look like "not run yet".
        render.update_manifest(set_id, {"status": "needs_review"})
        return {"set_id": set_id, "status": "needs_review", "stage": "extract",
                "problems": blocking, "seconds": round(time.time() - started, 1)}
    result = translate.translate_with_fallback(set_id, row["level"], fake=fake)
    summary = {"set_id": set_id, "model": result["model"], "used_fallback": result["used_fallback"],
               "repaired": [r["number"] for r in result.get("repairs", [])],
               "ruled": [f"{r['number']}: {r['verdict']}" for r in result.get("rulings", [])],
               "reused": sorted(map(int, result.get("reused", {})))}
    if result["fake"]:  # render refuses fake translations, by design
        return {**summary, "status": "translated (fake)", "stage": "translate",
                "problems": translate.failed(result), "seconds": round(time.time() - started, 1)}
    try:
        qa = render.render(set_id, output_root)
    except render.RenderError as exc:
        if not result["needs_review"]:
            raise
        # A translation already marked needs_review (e.g. an unclosed formula) may not compile:
        # that is the same verdict, not a crash.
        render.update_manifest(set_id, {"status": "needs_review"})
        return {**summary, "status": "needs_review", "stage": "render",
                "problems": translate.failed(result) + [f"could not be rendered: {str(exc)[:150]}"],
                "seconds": round(time.time() - started, 1)}
    return {**summary, "status": qa["status"], "stage": "render", "problems": qa["problems"],
            "output_path": qa["output_path"], "seconds": round(time.time() - started, 1)}


def run_sets(set_ids: list[str], workers: int = DEFAULT_WORKERS, fake: bool | None = None,
             redo: bool = False, output_root: str | None = None) -> list[dict]:
    with MANIFEST_PATH.open(encoding="utf-8") as f:
        status = {r["id"]: r for r in csv.DictReader(f)}
    unknown = [s for s in set_ids if s not in status]
    if unknown:
        raise KeyError(f"not in the manifest: {unknown}")
    todo = [s for s in set_ids if redo or status[s]["status"] != "done"]
    skipped = [s for s in set_ids if s not in todo]
    if skipped:
        say(f"skipping {len(skipped)} set(s) already done (use --redo to run them again)")
    waves = [[s for s in todo if status[s]["level"] == "junior"],
             [s for s in todo if status[s]["level"] != "junior"]]

    stop = threading.Event()
    results: list[dict] = [{"set_id": s, "status": "skipped (already done)"} for s in skipped]
    started = time.time()

    def one(set_id: str) -> dict:
        if stop.is_set():
            return {"set_id": set_id, "status": "not started (budget stop)"}
        try:
            summary = run_set(set_id, fake, output_root)
        except llm.BudgetExceeded as exc:
            stop.set()
            summary = {"set_id": set_id, "status": "stopped by budget", "problems": [str(exc)]}
        except Exception as exc:  # one broken set must not stop the batch
            summary = {"set_id": set_id, "status": "error", "problems": [f"{type(exc).__name__}: {exc}"],
                       "traceback": traceback.format_exc(limit=3)}
        extra = "".join(f"\n    {p}" for p in summary.get("problems", [])[:5])
        say(f"{summary['status']:>12}  {set_id}  ({summary.get('seconds', '-')} s){extra}")
        return summary

    for wave in waves:
        if not wave or stop.is_set():
            results += [{"set_id": s, "status": "not started (budget stop)"} for s in wave]
            continue
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results += list(pool.map(one, wave))

    report = {"output_root": output_root or "output", "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
              "seconds": round(time.time() - started, 1), "workers": workers, "fake": bool(fake),
              "spent_usd_total": llm.summary()["spent_usd"], "sets": results}
    out = Path("logs/batches") / f"batch_{time.strftime('%Y%m%dT%H%M%S', time.gmtime(started))}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    counts: dict[str, int] = {}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    say(f"\n{len(results)} set(s) in {report['seconds']} s with {workers} worker(s): {counts}; "
        f"total spend ${report['spent_usd_total']:.4f}. Report: {out}")
    return results
