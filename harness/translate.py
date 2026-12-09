"""Translate one extracted set with the versioned prompt, then check the reply.

Input:  work/<set_id>/extracted.json   (from `run.py extract`)
Output: work/<set_id>/translations/<model>__<prompt version>[__p<problems>].json

The checks never fix anything; they produce warnings that are saved with the
translation and shown on screen, so a person decides what to do.
"""

from __future__ import annotations

import base64
import json
import os
import re
from collections import Counter
from pathlib import Path

from harness import controls, llm, review, shared
from harness.pipeline import WORK_DIR

# v6 since 9 Nov 2026 (v5 + completeness and names rules); see prompts/v6/translate.md.
PROMPT_VERSION = os.getenv("TOT_PROMPT_VERSION", "v6")
# Chosen on 9 Nov 2026 after a six-model comparison (DECISIONS.md); override with TOT_MODEL or --model.
DEFAULT_MODEL = os.getenv("TOT_MODEL", "openai/gpt-6-luna")
# Backup when the default fails: passed every test so far, fastest, and a different provider,
# so an outage or quirk at one is unlikely to hit both. Override with TOT_FALLBACK_MODEL.
FALLBACK_MODEL = os.getenv("TOT_FALLBACK_MODEL", "google/gemini-2.5-flash")
# Room for hidden reasoning plus the answer; 4000 was too little for deepseek-v4.1-flash.
MAX_TOKENS = 8000
AGE_GROUPS = {
    "junior": "younger (school years 8-9, ages about 13-15)",
    "senior": "older (school years 10-11, ages about 15-17)",
}
CYRILLIC = re.compile(r"[А-Яа-яЁё]")
SOLUTION_WORDS = re.compile(r"\b(solutions?|hints?|answer\s*:)", re.I)
# The same words in the source: "имеет ли решение" ("has a solution") is part of a problem,
# not a leaked answer (27th Tournament). Only English mentions beyond the source's count.
SOURCE_SOLUTION_WORDS = re.compile(r"решени|подсказк|ответ\s*:", re.I)


def added_solution_words(text_ru: str, text_en: str) -> int:
    """How many more solution/hint/answer mentions the English has than the Russian."""
    return len(SOLUTION_WORDS.findall(text_en)) - len(SOURCE_SOLUTION_WORDS.findall(text_ru))


def load_prompt(version: str = PROMPT_VERSION) -> str:
    text = (Path("prompts") / version / "translate.md").read_text(encoding="utf-8")
    return re.sub(r"<!--.*?-->\s*", "", text, count=1, flags=re.S)  # header is for people, not the model


def build_prompt(extracted: dict, level: str, numbers: list[int] | None = None, skip: set[int] = frozenset()) -> str:
    """`numbers` limits a test run to some problems (and drops the footnote); `skip` leaves out
    problems whose English is reused from the junior paper (shared.py) and keeps the footnote."""
    problems = [p for p in extracted["problems"]
                if (not numbers or p["number"] in numbers) and p["number"] not in skip]
    source = {
        "problems": [{"number": p["number"], "text_ru": p["text_ru"], "author_ru": p["author_ru"] or ""}
                     for p in problems],
        "notes_ru": (extracted.get("notes_ru") or "") if not numbers else "",
    }
    prompt = load_prompt().replace("{{AGE_GROUP}}", AGE_GROUPS[level])
    if extracted.get("page_images") and "{{SOURCE_NOTE}}" in prompt:
        note = (Path("prompts") / PROMPT_VERSION / "pdf_source.md").read_text(encoding="utf-8").strip()
        prompt = prompt.replace("{{SOURCE_NOTE}}", note)
    else:
        prompt = prompt.replace("{{SOURCE_NOTE}}\n\n", "")  # HTML source: same text as before
    return prompt.replace("{{SOURCE_JSON}}", json.dumps(source, ensure_ascii=False, indent=1))


def build_messages(extracted: dict, level: str, numbers: list[int] | None = None,
                   skip: set[int] = frozenset()) -> list[dict]:
    """Text only for HTML sources; text plus the source page images for PDF sources."""
    prompt = build_prompt(extracted, level, numbers, skip)
    images = extracted.get("page_images") or []
    if not images:
        return [{"role": "user", "content": prompt}]
    parts = [{"type": "text", "text": prompt}]
    for path in images:
        data = base64.b64encode(Path(path).read_bytes()).decode()
        parts.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{data}"}})
    return [{"role": "user", "content": parts}]


# A single backslash followed by 2+ letters is a LaTeX command the model forgot
# to escape for JSON (\parallel, \frac, \ne). Left alone it either breaks the
# JSON ("\p" is invalid) or, worse, parses silently wrong: "\ne" would become a
# line break plus "e", and "\frac" a form feed plus "rac".
UNESCAPED_LATEX = re.compile(r"(?<!\\)\\(?=[A-Za-z]{2,})")
CONTROL_CHARS = re.compile(r"[\b\f\r\t\v]")


MATH_SPAN = re.compile(r"\$[^$]*\$")


def parse_reply(text: str) -> dict:
    """Read the model's JSON, tolerating ```json fences and unescaped LaTeX.

    LaTeX is repaired only inside $...$ formulas. Outside them "\\n" is a real
    line break (seen from claude-haiku-5.5: "vertex.\\nDetermine"), so treating
    every backslash-plus-letters as LaTeX would turn line breaks into "\\n" text.
    """
    if not (text or "").strip():
        raise ValueError("the model returned no text (it may have used its whole token allowance on reasoning)")
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < 0:
        raise ValueError("reply contains no JSON object")
    raw = text[start: end + 1]
    repaired = MATH_SPAN.sub(lambda m: UNESCAPED_LATEX.sub(r"\\\\", m.group(0)), raw)
    try:
        return json.loads(repaired)
    except json.JSONDecodeError:
        # Last resort for LaTeX outside $...$ (e.g. "\parallel" in plain text).
        return json.loads(UNESCAPED_LATEX.sub(r"\\\\", raw))


FRACTION = re.compile(r"\\[dt]?frac\s*\{?\s*(\d+)\s*\}?\s*\{?\s*(\d+)\s*\}?|(?<![\d.])(\d+)\s*/\s*(\d+)")


def _fraction_pairs(text: str) -> list[tuple[str, str]]:
    return [(m[0] or m[2], m[1] or m[3]) for m in FRACTION.findall(text)]


def _numbers(text: str) -> list[str]:
    return re.findall(r"\d+", text)


def check(source_problems: list[dict], reply: dict, notes_ru: str = "") -> list[str]:
    """Compare the translation with the source. Returns warnings (empty = passed)."""
    warnings = []
    got = reply.get("problems", [])
    want_numbers = [p["number"] for p in source_problems]
    got_numbers = [p.get("number") for p in got]
    if got_numbers != want_numbers:
        return [f"problem numbers {got_numbers} do not match the source {want_numbers}"]

    for src, out in zip(source_problems, got):
        n, text = src["number"], out.get("text_en") or ""
        if not text.strip():
            warnings.append(f"problem {n}: empty translation")
            continue
        # Count every occurrence, so "10 ... 10" can't pass with one 10 lost. Number words
        # count as numbers ("Ten weights" = 10), so a correct rephrasing isn't flagged.
        missing = sorted((Counter(_numbers(src["text_ru"])) - Counter(controls.numbers_in(text, ignore=set())))
                         .elements(), key=int)
        # A small fraction in a PDF comes out as its digits run together (½ -> "12"); the
        # translation writing it as \frac{1}{2} or 1/2 is not a lost number.
        fractions = {a + b for a, b in _fraction_pairs(text)}
        missing = [m for m in missing if m not in fractions]
        if missing:
            warnings.append(f"problem {n}: numbers missing from the translation: {missing}")
        if CYRILLIC.search(text) or CYRILLIC.search(out.get("author_en") or ""):
            warnings.append(f"problem {n}: Russian letters left in the translation")
        if bool(src["author_ru"]) != bool((out.get("author_en") or "").strip()):
            warnings.append(f"problem {n}: author present in source but not translation, or vice versa")
        if CONTROL_CHARS.search(text):
            warnings.append(f"problem {n}: hidden control characters (a LaTeX command was probably mangled)")
        if text.count("$") % 2:
            warnings.append(f"problem {n}: unbalanced $ signs (broken formula)")
        if added_solution_words(src["text_ru"], text) > 0:
            warnings.append(f"problem {n}: mentions a solution, hint or answer")
        ratio = len(text) / max(1, len(src["text_ru"]))
        if not 0.6 <= ratio <= 1.8:
            warnings.append(f"problem {n}: length is {ratio:.1f}x the Russian; check nothing was added or lost")
        if (out.get("translator_note") or "").strip():
            warnings.append(f"problem {n}: translator note: {out['translator_note']}")
    if notes_ru and not (reply.get("notes_en") or "").strip():
        warnings.append("the source footnote was not translated")
    return warnings


def _fake_reply(problems: list[dict], notes_ru: str) -> str:
    """Stand-in for the model in fake mode: keeps the numbers so the checks can run."""
    return json.dumps({
        "problems": [{"number": p["number"],
                      "text_en": f"[FAKE translation] Problem {p['number']} with numbers "
                                 + " ".join(_numbers(p["text_ru"])) + " " + "x" * len(p["text_ru"]),
                      "author_en": "A. Fake" if p["author_ru"] else "", "translator_note": ""}
                     for p in problems],
        "notes_en": "[FAKE note]" if notes_ru else "",
    })


NO_REVIEW_NEEDED = {"flags": [], "model": None, "request_hash": None, "cost_usd": 0.0}


def evaluate(set_id: str, extracted: dict, problems: list[dict], reply: dict, notes_ru: str,
             to_review: list[dict], partial: bool = False, fake: bool | None = None):
    """Every check on a (possibly merged) translation: code checks and the official-edition
    comparison on all `problems`, the meaning check only on `to_review`.
    Returns (warnings, control_flags, meaning check result or None if skipped)."""
    warnings = check(problems, reply, notes_ru)
    # Compare with the official English edition, if there is one (controls.csv).
    control_flags, _ = controls.compare(set_id, extracted, reply.get("problems", []))
    if partial:  # a partial run can only be compared problem by problem
        control_flags = [f for f in control_flags if f.startswith("problem ")]
    # Meaning check by a second model. Only worth paying for when the code checks pass:
    # a translation that fails them goes to the backup model anyway.
    meaning = None
    if not [w for w in warnings if "translator note" not in w]:
        meaning = (review.review(set_id, to_review, reply, extracted.get("page_images"), fake=fake)
                   if to_review else dict(NO_REVIEW_NEEDED))
    return warnings, control_flags, meaning


def translate(set_id: str, level: str, model: str = DEFAULT_MODEL,
              numbers: list[int] | None = None, fake: bool | None = None, reuse: bool = False) -> dict:
    """`reuse` takes the English of problems shared with the junior paper (shared.py) instead of
    translating them again. Off by default, so model comparisons always translate everything."""
    extracted = json.loads((WORK_DIR / set_id / "extracted.json").read_text(encoding="utf-8"))
    problems = [p for p in extracted["problems"] if not numbers or p["number"] in numbers]
    notes_ru = (extracted.get("notes_ru") or "") if not numbers else ""
    reused, share_notes = shared.find_reusable(set_id, problems, PROMPT_VERSION) if reuse and not numbers else ({}, [])
    to_send = [p for p in problems if p["number"] not in reused]

    if to_send or notes_ru:
        response = llm.call_model(
            build_messages(extracted, level, numbers, skip=set(reused)), model=model, set_id=set_id,
            step="translate", prompt_version=PROMPT_VERSION, max_tokens=MAX_TOKENS, fake=fake,
            fake_response=_fake_reply(to_send, notes_ru),
        )
    else:  # every problem is shared with the junior paper: nothing to send
        response = {"text": json.dumps({"problems": [], "notes_en": ""}), "cost_usd": 0.0,
                    "cached": False, "request_hash": None}
    control_flags, meaning = [], None
    try:
        reply = parse_reply(response["text"])
        if reused:
            reply["problems"] = sorted(reply.get("problems", []) + [
                {"number": n, **{k: r[k] for k in ("text_en", "author_en", "translator_note")}}
                for n, r in reused.items()], key=lambda p: p.get("number") or 0)
        # Reused problems were already reviewed with the junior set.
        warnings, control_flags, meaning = evaluate(set_id, extracted, problems, reply, notes_ru,
                                                    to_send, partial=bool(numbers), fake=fake)
    except (ValueError, json.JSONDecodeError) as exc:
        reply, warnings = {"raw": response["text"]}, [f"could not read the reply as JSON: {exc}"]
        control_flags = ["not compared: there is no readable translation"]

    result = {
        "set_id": set_id, "model": model, "prompt_version": PROMPT_VERSION,
        "problems_requested": numbers or "all", "cost_usd": response["cost_usd"],
        "request_hash": response.get("request_hash"),
        "cached": response["cached"], "fake": bool(fake if fake is not None else os.getenv("TOT_FAKE_LLM") == "1"),
        "warnings": warnings, "control_flags": control_flags,
        "meaning_flags": meaning["flags"] if meaning else ["meaning check skipped: the code checks failed"],
        "meaning_check": {k: v for k, v in meaning.items() if k != "flags"} if meaning else None,
        "control": (controls.load_controls().get(set_id) or {}).get("control_url"),
        "reused": {str(n): {k: r[k] for k in ("from_set", "from_number", "model")} for n, r in reused.items()},
        "sharing_notes": share_notes,
        "translation": reply,
    }
    slug = model.replace("/", "_") + f"__{PROMPT_VERSION}"
    if numbers:
        slug += "__p" + "-".join(map(str, numbers))
    if result["fake"]:
        slug += "__fake"
    out = WORK_DIR / set_id / "translations" / f"{slug}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    result["path"] = str(out)
    return result


def failed(result: dict) -> list[str]:
    """Reasons a translation can't be used as it is. A translator note alone is not a failure."""
    return ([w for w in result["warnings"] if "translator note" not in w] + result["control_flags"]
            + result.get("meaning_flags", []))


def translate_with_fallback(set_id: str, level: str, numbers: list[int] | None = None,
                            fake: bool | None = None, models: tuple[str, ...] | None = None) -> dict:
    """Try the default model, then the backup if the first errors, returns nothing,
    returns something unreadable or fails a check. Every attempt is saved and traced;
    the chosen one is also written to work/<set_id>/translation.json for the renderer.

    When only the meaning check failed, the flagged problems are repaired instead of
    re-translating the whole set (repair.py): fix rather than switch."""
    from harness import repair  # repair imports this module

    models = models or (DEFAULT_MODEL, FALLBACK_MODEL)
    attempts, results = [], []
    for i, model in enumerate(models):
        try:
            result = translate(set_id, level, model, numbers, fake, reuse=True)
        except llm.ModelError as exc:  # BudgetExceeded is not caught: the budget stops everything
            attempts.append({"model": model, "error": str(exc)[:300]})
            continue
        reasons = failed(result)
        attempts.append({"model": model, "step": "translate", "path": result["path"], "problems_found": reasons,
                         "request_hash": result.get("request_hash"),
                         "review_model": (result.get("meaning_check") or {}).get("model"),
                         "review_request_hash": (result.get("meaning_check") or {}).get("request_hash")})
        results.append(result)
        if not reasons:
            break
        findings = repair.flagged_problems(result) if not numbers else None
        if findings:
            try:
                repaired, steps = repair.repair_and_escalate(set_id, level, result, findings,
                                                             backup_models=models[i + 1:], fake=fake)
            except llm.ModelError as exc:
                attempts.append({"model": model, "step": "repair", "error": str(exc)[:300]})
            else:
                attempts += steps
                results.append(repaired)
                break  # repaired, or handed to a person; a whole-set backup would undo good problems
    if not results:
        raise llm.ModelError(f"every model failed for {set_id}: {attempts}")

    def badness(r):  # a disagreement note restates a finding; it is not an extra problem
        return len([f for f in failed(r) if "translator disagrees" not in f])
    chosen = min(results, key=badness)  # first clean one, else the least bad
    repaired = [r for r in results if "repairs" in r]
    if repaired and badness(repaired[-1]) <= badness(chosen):
        chosen = repaired[-1]  # on a tie, keep the version that records the repair or disagreement
    chosen = {**chosen, "attempts": attempts, "used_fallback": chosen["model"] != models[0],
              "needs_review": bool(failed(chosen))}
    if not numbers:
        out = WORK_DIR / set_id / ("translation__fake.json" if chosen["fake"] else "translation.json")
        out.write_text(json.dumps({k: v for k, v in chosen.items() if k != "path"},
                                  ensure_ascii=False, indent=2), encoding="utf-8")
        chosen["chosen_path"] = str(out)
    return chosen
