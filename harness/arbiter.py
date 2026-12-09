"""Tie-break: a third model settles what the translator and the meaning check still
disagree on after the repair step, instead of sending the set to a person.

When: only after repair.py has run, only for problems still in dispute (the translator
kept its English and gave a reason, or its fix was still flagged), and only when the
translation passes the code checks.

What it sees: the Russian, the English, the reviewer's findings and the translator's
reply (prompts/arbiter/). For PDF sources also the page images.

What it decides, per problem:
  - "translation_ok": the English stands; the dispute is closed.
  - "reviewer_right": its corrected English replaces the old one. That text then goes
    through every code check again; if it fails one, the set is needs_review.
A reply that can't be read, or has no ruling for a problem, closes nothing.

Every ruling is kept in the translation record, the set's qa.json and the PDF footer.
"""

from __future__ import annotations

import base64
import json
import os
import re
from pathlib import Path

from harness import llm, translate

MODEL = os.getenv("TOT_ARBITER_MODEL", "anthropic/claude-sonnet-5.5")
PROMPT_VERSION = os.getenv("TOT_ARBITER_PROMPT_VERSION", "v1")
MAX_TOKENS = 8000
VERDICTS = ("translation_ok", "reviewer_right")


def build_messages(disputes: list[dict], page_images: list[str]) -> list[dict]:
    folder = Path("prompts/arbiter") / PROMPT_VERSION
    prompt = re.sub(r"<!--.*?-->\s*", "", (folder / "arbiter.md").read_text(encoding="utf-8"), count=1, flags=re.S)
    if page_images:
        prompt = prompt.replace("{{SOURCE_NOTE}}", (folder / "pdf_source.md").read_text(encoding="utf-8").strip())
    else:
        prompt = prompt.replace("{{SOURCE_NOTE}}\n\n", "")
    prompt = prompt.replace("{{PROBLEMS_JSON}}", json.dumps({"problems": disputes}, ensure_ascii=False, indent=1))
    if not page_images:
        return [{"role": "user", "content": prompt}]
    parts = [{"type": "text", "text": prompt}]
    for path in page_images:
        data = base64.b64encode(Path(path).read_bytes()).decode()
        parts.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{data}"}})
    return [{"role": "user", "content": parts}]


def rule(set_id: str, disputes: list[dict], page_images: list[str],
         fake: bool | None = None) -> tuple[dict[int, dict], dict]:
    """Ask the arbiter about each dispute ({number, russian, english, reviewer_findings,
    translator_reply}). Returns ({number: ruling}, call record). Only well-formed rulings
    are returned: a verdict from VERDICTS and, for reviewer_right, non-empty English."""
    fake_reply = json.dumps({"rulings": [{"number": d["number"], "verdict": "translation_ok", "reason": "fake",
                                          "text_en": d["english"]} for d in disputes]})
    response = llm.call_model(build_messages(disputes, page_images), model=MODEL, set_id=set_id, step="arbiter",
                              prompt_version=f"arbiter-{PROMPT_VERSION}", max_tokens=MAX_TOKENS,
                              fake=fake, fake_response=fake_reply)
    record = {"model": MODEL, "step": "arbiter", "problems": [d["number"] for d in disputes],
              "request_hash": response.get("request_hash"), "cost_usd": response.get("cost_usd", 0.0)}
    try:
        answer = translate.parse_reply(response["text"]).get("rulings") or []
    except (ValueError, json.JSONDecodeError) as exc:
        record["error"] = f"could not read the reply as JSON: {exc}"
        return {}, record
    wanted = {d["number"] for d in disputes}
    rulings = {}
    for r in answer:
        n, verdict, text = r.get("number"), r.get("verdict"), (r.get("text_en") or "").strip()
        if n in wanted and verdict in VERDICTS and (verdict == "translation_ok" or text):
            rulings[n] = {"number": n, "verdict": verdict, "reason": r.get("reason", ""), "text_en": text}
    return rulings, record
