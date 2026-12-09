"""Meaning check: a second model, from a different provider, compares each Russian
problem with its English translation and lists anything missing, added or changed.

Code checks see numbers, formulas and leftover Russian. They cannot see a condition
that was weakened ("vertex to vertex" -> "at a vertex") or dropped ("n factors in
total"), because both keep every number. This step catches those.

It only judges; it never rewrites. A finding becomes a warning on the translation,
so translate_with_fallback() tries the backup model and, if that fails too, marks
the set needs_review.
"""

from __future__ import annotations

import base64
import json
import os
import re
from pathlib import Path

from harness import llm

REVIEW_PROMPT_VERSION = os.getenv("TOT_REVIEW_PROMPT_VERSION", "v2")
# Anthropic, so it differs from both the translator (OpenAI) and the backup (Google).
REVIEW_MODEL = os.getenv("TOT_REVIEW_MODEL", "anthropic/claude-haiku-5.5")
# The phrase-by-phrase alignment is long: 4000 cut off 3 of 4 replies on the 31-fall sets.
MAX_TOKENS = 12000


def load_prompt(version: str = REVIEW_PROMPT_VERSION) -> str:
    text = (Path("prompts/review") / version / "review.md").read_text(encoding="utf-8")
    return re.sub(r"<!--.*?-->\s*", "", text, count=1, flags=re.S)


def build_messages(source_problems: list[dict], reply: dict, page_images: list[str] | None = None) -> list[dict]:
    english = {p.get("number"): p.get("text_en") or "" for p in reply.get("problems", [])}
    pairs = [{"number": p["number"], "russian": p["text_ru"], "english": english.get(p["number"], "")}
             for p in source_problems]
    prompt = load_prompt()
    if page_images:
        note = (Path("prompts/review") / REVIEW_PROMPT_VERSION / "pdf_source.md").read_text(encoding="utf-8").strip()
        prompt = prompt.replace("{{SOURCE_NOTE}}", note)
    else:
        prompt = prompt.replace("{{SOURCE_NOTE}}\n\n", "")
    prompt = prompt.replace("{{PAIRS_JSON}}", json.dumps({"problems": pairs}, ensure_ascii=False, indent=1))
    if not page_images:
        return [{"role": "user", "content": prompt}]
    parts = [{"type": "text", "text": prompt}]
    for path in page_images:
        data = base64.b64encode(Path(path).read_bytes()).decode()
        parts.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{data}"}})
    return [{"role": "user", "content": parts}]


def parse_review(text: str, numbers: list[int]) -> dict[int, list[dict]]:
    """{problem number: issues}. Raises ValueError if the reply can't be trusted."""
    from harness.translate import parse_reply  # same JSON tolerance as the translation step
    data = parse_reply(text)
    got = {p.get("number"): p for p in data.get("problems", [])}
    if sorted(got) != sorted(numbers):
        raise ValueError(f"review covers problems {sorted(got)}, expected {sorted(numbers)}")
    result = {}
    for n in numbers:
        entry = got[n]
        issues = entry.get("issues") or []
        if entry.get("same_meaning") is False and not issues:
            issues = [{"kind": "changed", "russian": "", "english": "", "explanation": "reviewer gave no detail"}]
        result[n] = [] if entry.get("same_meaning") is True and not issues else issues
    return result


def describe(issue: dict) -> str:
    kind = issue.get("kind", "changed")
    ru, en = issue.get("russian", ""), issue.get("english", "")
    what = f'"{ru}"' + (f' -> "{en}"' if en else "")
    return f"{kind}: {what}. {issue.get('explanation', '')}".strip()


def review(set_id: str, source_problems: list[dict], reply: dict, page_images: list[str] | None = None,
           model: str = REVIEW_MODEL, fake: bool | None = None) -> dict:
    """Returns {"flags": [...], "issues": {n: [...]}, "model", "cost_usd", "request_hash"}.
    A reviewer that errors or replies unreadably is itself a flag: unchecked is not clean."""
    numbers = [p["number"] for p in source_problems]
    fake_reply = json.dumps({"problems": [{"number": n, "same_meaning": True, "issues": []} for n in numbers]})
    base = {"model": model, "prompt_version": REVIEW_PROMPT_VERSION}
    try:
        response = llm.call_model(build_messages(source_problems, reply, page_images), model=model,
                                  set_id=set_id, step="review", prompt_version=f"review-{REVIEW_PROMPT_VERSION}",
                                  max_tokens=MAX_TOKENS, fake=fake, fake_response=fake_reply)
    except llm.BudgetExceeded:
        raise
    except llm.ModelError as exc:
        return {**base, "flags": [f"meaning check not done: {str(exc)[:200]}"], "issues": {},
                "cost_usd": 0.0, "request_hash": None}
    try:
        issues = parse_review(response["text"], numbers)
        flags = [f"problem {n}: meaning check: {describe(i)}" for n, found in issues.items() for i in found]
    except (ValueError, json.JSONDecodeError) as exc:
        issues, flags = {}, [f"meaning check not done: unreadable reply ({exc})"]
    return {**base, "flags": flags, "issues": {str(n): v for n, v in issues.items()},
            "cost_usd": response["cost_usd"], "request_hash": response.get("request_hash"),
            "cached": response["cached"]}
