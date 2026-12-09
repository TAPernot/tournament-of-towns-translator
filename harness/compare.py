"""Side-by-side report of every saved translation of one set.

Writes logs/comparisons/model_comparison_<set_id>__<prompt version>.md: cost, tokens, time and warnings per
model, then each problem in Russian followed by every model's English, and a
projection of what each model would cost for the whole archive.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from harness import controls, llm
from harness.translate import PROMPT_VERSION
from harness.inventory import MANIFEST_PATH
from harness.pipeline import WORK_DIR

REPORT_DIR = Path("logs/comparisons")


def _sets_needing_translation() -> int:
    with MANIFEST_PATH.open(encoding="utf-8") as f:
        return sum(1 for r in csv.DictReader(f) if r["scope"] == "in_scope" and r["language"] == "ru")


def compare(set_id: str, prompt_version: str = PROMPT_VERSION) -> Path:
    extracted = json.loads((WORK_DIR / set_id / "extracted.json").read_text(encoding="utf-8"))
    runs = []
    for path in sorted((WORK_DIR / set_id / "translations").glob("*.json")):
        run = json.loads(path.read_text(encoding="utf-8"))
        if run["fake"] or run["problems_requested"] != "all" or run["prompt_version"] != prompt_version:
            continue  # only full, real translations made with the same prompt are comparable
        calls = [e for e in llm.read_trace() if e.get("set_id") == set_id and e.get("model") == run["model"]
                 and e.get("prompt_version") == run["prompt_version"] and not e.get("cached")
                 and not e.get("fake") and e.get("status") == "ok" and (e.get("input_tokens") or 0) > 900]
        run["call"] = calls[-1] if calls else {}
        runs.append(run)

    # Re-run the control comparison now, so older saved translations are checked too.
    control_entry = controls.load_controls().get(set_id)
    official, known = {}, []
    for run in runs:
        run["control_flags"], control = controls.compare(set_id, extracted, run["translation"].get("problems", []))
        if control:
            official = {p["number"]: p["text"] for p in control["problems"]}
            known = control.get("known_differences", [])

    n_sets = _sets_needing_translation()
    lines = [f"# Model comparison: {set_id}", "",
             f"Prompt {prompt_version}, same input for every model. "
             f"Projection assumes the {n_sets} in-scope Russian sets cost about the same each "
             "(advanced sets are longer, so treat it as a lower bound).", ""]
    if control_entry:
        lines += [f"**Official English edition (disclosed control, used for checking only):** "
                  f"{control_entry['control_url']}, {control_entry['publisher']}. It is a free adaptation, "
                  "so 'vs official' compares facts (problem count, points, numbers), not wording.", ""]
    else:
        lines += ["No official English edition is recorded for this set.", ""]
    lines += ["| Model | Cost | Tokens in / out | Seconds | Own checks | vs official | Whole archive (est.) |",
              "|---|---|---|---|---|---|---|"]
    for run in runs:
        call = run["call"]
        cost = call.get("cost_usd", 0.0)
        checks = "pass" if not run["warnings"] else f"{len(run['warnings'])} warning(s)"
        vs = "—" if not control_entry else ("match" if not run["control_flags"] else f"{len(run['control_flags'])} flag(s)")
        lines.append(f"| `{run['model']}` | ${cost:.4f} | {call.get('input_tokens')} / {call.get('output_tokens')} "
                     f"| {call.get('duration_s')} | {checks} | {vs} | ${cost * n_sets:.2f} |")

    for problem in extracted["problems"]:
        n = problem["number"]
        lines += ["", f"## Problem {n} ({problem['points']} points)", "", f"**Russian:** {problem['text_ru']}", ""]
        if n in official:
            lines += [f"**Official English (control):** {official[n]}", ""]
        for run in runs:
            match = [p for p in run["translation"].get("problems", []) if p.get("number") == n]
            text = match[0]["text_en"] if match else "(missing)"
            author = match[0].get("author_en", "") if match else ""
            lines.append(f"- **{run['model']}:** {text} — *{author}*")
    if extracted.get("notes_ru"):
        lines += ["", "## Footnote", "", f"**Russian:** {extracted['notes_ru']}", ""]
        lines += [f"- **{run['model']}:** {run['translation'].get('notes_en', '(missing)')}" for run in runs]

    lines += ["", "## Warnings (own checks against the Russian)", ""]
    for run in runs:
        lines += [f"- `{run['model']}`: {w}" for w in run["warnings"]] or [f"- `{run['model']}`: none"]
    if control_entry:
        lines += ["", "## Known differences between the official edition and the Russian", "",
                  "Found by running the Russian itself through the same comparison, so they are not "
                  "translation errors and are not flagged:", ""]
        lines += [f"- {k}" for k in known] or ["- none"]
        lines += ["", "## Flags against the official English edition (beyond the known differences)", ""]
        for run in runs:
            lines += [f"- `{run['model']}`: {f}" for f in run["control_flags"]] or [f"- `{run['model']}`: none"]

    out = REPORT_DIR / f"model_comparison_{set_id}__{prompt_version}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out
