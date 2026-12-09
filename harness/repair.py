"""Fix rather than switch: when the meaning check flags some problems, correct just those.

Escalation, per flagged problem:
  1. repair: the translator gets the Russian, its English and the reviewer's findings, and
     corrects only what is wrong (prompts/repair/). It may disagree with the reviewer.
  2. if the corrected English is still flagged: the backup model translates those problems
     only (the normal translation prompt), and they are reviewed again.
  3. if still flagged, or the translator disagreed: a third model settles it (arbiter.py),
     problem by problem. Whatever it can't settle, or a correction of its that fails the
     code checks, leaves the set needs_review.

Everything else in the set stays as it was. Code checks and the official-edition
comparison rerun on the whole merged set; the meaning check reruns only on the
problems that changed.
"""

from __future__ import annotations

import base64
import copy
import json
import os
import re
from pathlib import Path

from harness import arbiter, llm, translate

REPAIR_PROMPT_VERSION = os.getenv("TOT_REPAIR_PROMPT_VERSION", "v1")
MAX_TOKENS = 8000
FLAG = re.compile(r"^problem (\d+): meaning check: (.*)$", re.S)


def flagged_problems(result: dict) -> dict[int, list[str]] | None:
    """{problem number: findings} when the meaning check is the only thing that failed and
    every finding names a problem; None otherwise (then the whole set goes to the backup)."""
    if [w for w in result["warnings"] if "translator note" not in w] or result["control_flags"]:
        return None
    found: dict[int, list[str]] = {}
    for flag in result.get("meaning_flags", []):
        m = FLAG.match(flag)
        if not m:  # e.g. "meaning check not done": nothing specific to repair
            return None
        found.setdefault(int(m.group(1)), []).append(m.group(2))
    return found or None


def load_prompt() -> str:
    text = (Path("prompts/repair") / REPAIR_PROMPT_VERSION / "repair.md").read_text(encoding="utf-8")
    return re.sub(r"<!--.*?-->\s*", "", text, count=1, flags=re.S)


def build_messages(extracted: dict, reply: dict, findings: dict[int, list[str]]) -> list[dict]:
    russian = {p["number"]: p["text_ru"] for p in extracted["problems"]}
    english = {p.get("number"): p.get("text_en") or "" for p in reply.get("problems", [])}
    items = [{"number": n, "russian": russian[n], "your_english": english.get(n, ""),
              "reviewer_findings": findings[n]} for n in sorted(findings)]
    images = extracted.get("page_images") or []
    prompt = load_prompt()
    if images:
        note = (Path("prompts/repair") / REPAIR_PROMPT_VERSION / "pdf_source.md").read_text(encoding="utf-8")
        prompt = prompt.replace("{{SOURCE_NOTE}}", note.strip())
    else:
        prompt = prompt.replace("{{SOURCE_NOTE}}\n\n", "")
    prompt = prompt.replace("{{PROBLEMS_JSON}}", json.dumps({"problems": items}, ensure_ascii=False, indent=1))
    if not images:
        return [{"role": "user", "content": prompt}]
    parts = [{"type": "text", "text": prompt}]
    for path in images:
        data = base64.b64encode(Path(path).read_bytes()).decode()
        parts.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{data}"}})
    return [{"role": "user", "content": parts}]


def _merge(reply: dict, new_text: dict[int, str]) -> dict:
    merged = copy.deepcopy(reply)
    for p in merged.get("problems", []):
        if p.get("number") in new_text:
            p["text_en"] = new_text[p["number"]]
    return merged


def _flags_for(result_flags: list[str], numbers: set[int]) -> list[str]:
    return [f for f in result_flags if (m := FLAG.match(f)) and int(m.group(1)) in numbers]


def _recheck(set_id, extracted, reply, changed: set[int], carried_flags: list[str], fake):
    """Run every check on the merged reply; review only the changed problems."""
    problems = extracted["problems"]
    to_review = [p for p in problems if p["number"] in changed]
    warnings, control_flags, meaning = translate.evaluate(
        set_id, extracted, problems, reply, extracted.get("notes_ru") or "", to_review, fake=fake)
    meaning = meaning or {"flags": ["meaning check skipped: the code checks failed"], "model": None,
                          "request_hash": None, "cost_usd": 0.0}
    return warnings, control_flags, meaning, meaning["flags"] + carried_flags


def _about(flag: str, n: int) -> bool:
    m = FLAG.match(flag)
    return bool(m and int(m.group(1)) == n) or flag.startswith(f"problem {n}: translator disagrees")


def _tie_break(set_id, extracted, merged, warnings, control_flags, meaning_flags, disagreements, repairs, fake):
    """Step 3. Returns the updated (merged, warnings, control_flags, meaning_flags,
    disagreements, rulings, attempt record or None)."""
    disputed = sorted({int(m.group(1)) for f in meaning_flags if (m := FLAG.match(f))}
                      | {d["number"] for d in disagreements})
    if not disputed:
        return merged, warnings, control_flags, meaning_flags, disagreements, [], None
    russian = {p["number"]: p["text_ru"] for p in extracted["problems"]}
    english = {p.get("number"): p.get("text_en") or "" for p in merged.get("problems", [])}
    replies = {d["number"]: f"kept its English: {d['reason']}" for d in disagreements}
    for r in repairs:
        replies.setdefault(r["number"], f"changed its English ({r['reason']}), and the reviewer still objected")
    disputes = [{"number": n, "russian": russian[n], "english": english.get(n, ""),
                 "reviewer_findings": [FLAG.match(f).group(2) for f in meaning_flags
                                       if FLAG.match(f) and int(FLAG.match(f).group(1)) == n],
                 "translator_reply": replies.get(n, "")} for n in disputed]
    try:
        verdicts, record = arbiter.rule(set_id, disputes, extracted.get("page_images") or [], fake=fake)
    except llm.BudgetExceeded:
        raise
    except llm.ModelError as exc:
        return (merged, warnings, control_flags, meaning_flags, disagreements, [],
                {"model": arbiter.MODEL, "step": "arbiter", "problems": disputed, "error": str(exc)[:300]})

    rewrites = {n: v["text_en"] for n, v in verdicts.items() if v["verdict"] == "reviewer_right"}
    settled = set(verdicts)
    if rewrites:
        # The corrected English must pass every code check, like any other translation.
        candidate = _merge(merged, rewrites)
        w2, c2, _, _ = _recheck(set_id, extracted, candidate, set(), [], fake)
        if [w for w in w2 if "translator note" not in w] or c2:
            settled -= set(rewrites)
            meaning_flags = meaning_flags + [f"problem {n}: the tie-break's corrected English failed the code "
                                             f"checks: {'; '.join(w2 + c2)[:200]}" for n in sorted(rewrites)]
            rewrites = {}
        else:
            merged, warnings, control_flags = candidate, w2, c2
    rulings = [{"number": n, "by": arbiter.MODEL, "prompt_version": arbiter.PROMPT_VERSION,
                "verdict": verdicts[n]["verdict"], "reason": verdicts[n]["reason"],
                "findings": next(d["reviewer_findings"] for d in disputes if d["number"] == n),
                "translator_reply": replies.get(n, ""), "before": english.get(n, ""),
                "after": rewrites.get(n, english.get(n, ""))} for n in sorted(settled)]
    meaning_flags = [f for f in meaning_flags if not any(_about(f, n) for n in settled)]
    disagreements = [d for d in disagreements if d["number"] not in settled]
    record["problems_found"] = meaning_flags
    record["settled"] = sorted(settled)
    return merged, warnings, control_flags, meaning_flags, disagreements, rulings, record


def repair_and_escalate(set_id: str, level: str, result: dict, findings: dict[int, list[str]],
                        backup_models: tuple[str, ...] = (), fake: bool | None = None) -> tuple[dict, list[dict]]:
    """Returns (new result, attempt records). The result has the usual fields plus
    "repairs" (what was changed and why), "disagreements" and "problem_models"."""
    extracted = json.loads((translate.WORK_DIR / set_id / "extracted.json").read_text(encoding="utf-8"))
    model, reply = result["model"], result["translation"]
    attempts: list[dict] = []
    fake_reply = json.dumps({"problems": [
        {"number": n, "changed": True, "reason": "fake",
         "text_en": next(p["text_en"] for p in reply["problems"] if p["number"] == n)} for n in sorted(findings)]})

    # 1. Repair by the same model.
    response = llm.call_model(build_messages(extracted, reply, findings), model=model, set_id=set_id,
                              step="repair", prompt_version=f"repair-{REPAIR_PROMPT_VERSION}",
                              max_tokens=MAX_TOKENS, fake=fake, fake_response=fake_reply)
    repairs, disagreements, new_text = [], [], {}
    try:
        answer = {p.get("number"): p for p in translate.parse_reply(response["text"]).get("problems", [])}
    except (ValueError, json.JSONDecodeError):
        answer = {}
    for n in sorted(findings):
        entry = answer.get(n)
        if not entry or not (entry.get("text_en") or "").strip():
            disagreements.append({"number": n, "reason": "the repair reply had no usable answer"})
        elif entry.get("changed"):
            new_text[n] = entry["text_en"]
            repairs.append({"number": n, "by": model, "findings": findings[n], "reason": entry.get("reason", ""),
                            "before": next(p["text_en"] for p in reply["problems"] if p["number"] == n),
                            "after": entry["text_en"]})
        else:
            disagreements.append({"number": n, "reason": entry.get("reason", "")})

    # A disagreement keeps the original English and its findings, and goes to a person.
    carried = _flags_for(result["meaning_flags"], {d["number"] for d in disagreements})
    carried += [f"problem {d['number']}: translator disagrees with the meaning check: {d['reason']}"
                for d in disagreements]
    merged = _merge(reply, new_text)
    warnings, control_flags, meaning, meaning_flags = _recheck(set_id, extracted, merged, set(new_text),
                                                               carried, fake)
    attempts.append({"model": model, "step": "repair", "problems": sorted(findings),
                     "request_hash": response.get("request_hash"), "review_request_hash": meaning.get("request_hash"),
                     "review_model": meaning.get("model"),
                     "problems_found": [w for w in warnings if "translator note" not in w] + control_flags
                     + meaning_flags})
    problem_models = {}

    # 2. Problems still flagged after a repair go to the backup model, those problems only.
    still = {int(FLAG.match(f).group(1)) for f in meaning["flags"] if FLAG.match(f)} & set(new_text)
    clean_code = not [w for w in warnings if "translator note" not in w] and not control_flags
    for backup in backup_models:
        if not still or not clean_code:
            break
        try:
            resp = llm.call_model(translate.build_messages(extracted, level, sorted(still)), model=backup,
                                  set_id=set_id, step="translate", prompt_version=translate.PROMPT_VERSION,
                                  max_tokens=translate.MAX_TOKENS, fake=fake,
                                  fake_response=translate._fake_reply(
                                      [p for p in extracted["problems"] if p["number"] in still], ""))
            got = {p.get("number"): p.get("text_en") for p in translate.parse_reply(resp["text"]).get("problems", [])}
        except (llm.ModelError, ValueError, json.JSONDecodeError) as exc:
            attempts.append({"model": backup, "step": "backup for problems", "problems": sorted(still),
                             "error": str(exc)[:300]})
            continue
        candidate = _merge(merged, {n: got[n] for n in still if got.get(n)})
        w2, c2, m2, f2 = _recheck(set_id, extracted, candidate, still, carried, fake)
        attempts.append({"model": backup, "step": "backup for problems", "problems": sorted(still),
                         "request_hash": resp.get("request_hash"), "review_request_hash": m2.get("request_hash"),
                         "review_model": m2.get("model"),
                         "problems_found": [w for w in w2 if "translator note" not in w] + c2 + f2})
        before = len([w for w in warnings if "translator note" not in w]) + len(control_flags) + len(meaning_flags)
        after = len([w for w in w2 if "translator note" not in w]) + len(c2) + len(f2)
        if after < before:  # keep the backup's version only if it is better
            fixed = still - {int(FLAG.match(f).group(1)) for f in m2["flags"] if FLAG.match(f)}
            for n in still:
                problem_models[str(n)] = backup
                repairs.append({"number": n, "by": backup, "findings": findings[n],
                                "reason": "re-translated by the backup model after the repair was still flagged",
                                "before": new_text.get(n), "after": got.get(n)})
            merged, warnings, control_flags, meaning, meaning_flags = candidate, w2, c2, m2, f2
            still -= fixed

    # 3. Still in dispute: the tie-break model rules, problem by problem.
    rulings = []
    clean_code = not [w for w in warnings if "translator note" not in w] and not control_flags
    if clean_code:
        merged, warnings, control_flags, meaning_flags, disagreements, rulings, record = _tie_break(
            set_id, extracted, merged, warnings, control_flags, meaning_flags, disagreements, repairs, fake)
        if record:
            attempts.append(record)

    new_result = {**result, "translation": merged, "warnings": warnings, "control_flags": control_flags,
                  "meaning_flags": meaning_flags,
                  "meaning_check": {k: v for k, v in meaning.items() if k != "flags"},
                  "repairs": repairs, "disagreements": disagreements, "problem_models": problem_models,
                  "rulings": rulings,
                  "repair_prompt_version": REPAIR_PROMPT_VERSION}
    slug = model.replace("/", "_") + f"__{translate.PROMPT_VERSION}__repair-{REPAIR_PROMPT_VERSION}"
    if new_result.get("fake"):
        slug += "__fake"
    out = translate.WORK_DIR / set_id / "translations" / f"{slug}.json"
    out.write_text(json.dumps({k: v for k, v in new_result.items() if k != "path"}, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    new_result["path"] = str(out)
    return new_result, attempts
