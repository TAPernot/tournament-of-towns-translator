"""Problems shared between the junior and senior papers of one round.

The Tournament often sets the same problem for both age groups (in the 31st autumn
round: basic junior 4 = senior 1, advanced junior 7 = senior 6). Translating it
twice costs twice and gives two different English versions ("Maxim" vs "Maksim").

Rule: the junior set always translates its own problems. A senior problem whose
Russian text and author are identical (ignoring spacing) to a problem of the
junior paper of the same round reuses that English, but only when the junior
translation is clean (not needs_review, not fake) and made with the same prompt
version. Near-matches are translated separately: a senior version with an extra
part or a different number must not get the junior English.

A fixed owner (junior) keeps the result the same whatever order sets are run in.
"""

from __future__ import annotations

import csv
import json
import re
import unicodedata

from harness.inventory import MANIFEST_PATH
from harness.pipeline import WORK_DIR

OWNER_LEVEL = "junior"
SAME_PAPER = ("tournament", "round", "variant", "date")


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text or "")).strip()


def owner_sets(set_id: str) -> list[str]:
    """The junior set(s) of the same round and variant; empty for a junior set."""
    with MANIFEST_PATH.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    me = next(r for r in rows if r["id"] == set_id)
    if me["level"] == OWNER_LEVEL:
        return []
    return [r["id"] for r in rows if r["id"] != set_id and r["level"] == OWNER_LEVEL
            and r["kind"] == "problem_set" and all(r[k] == me[k] for k in SAME_PAPER)]


def find_reusable(set_id: str, problems: list[dict], prompt_version: str) -> tuple[dict[int, dict], list[str]]:
    """({problem number: reused English}, notes on why something was not reused)."""
    reused, notes = {}, []
    for owner in owner_sets(set_id):
        own_extracted = WORK_DIR / owner / "extracted.json"
        if not own_extracted.exists():
            continue
        own_problems = json.loads(own_extracted.read_text(encoding="utf-8"))["problems"]
        matches = {p["number"]: q["number"] for p in problems for q in own_problems
                   if normalise(p["text_ru"]) == normalise(q["text_ru"])
                   and normalise(p["author_ru"]) == normalise(q["author_ru"])}
        if not matches:
            continue
        chosen_path = WORK_DIR / owner / "translation.json"
        chosen = json.loads(chosen_path.read_text(encoding="utf-8")) if chosen_path.exists() else None
        why_not = (f"{owner} is not translated yet" if not chosen
                   else f"{owner} needs review" if chosen.get("needs_review")
                   else f"{owner} was translated with prompt {chosen.get('prompt_version')}, not {prompt_version}"
                   if chosen.get("prompt_version") != prompt_version else None)
        if why_not:
            notes.append(f"problems {sorted(matches)} are shared with {owner} but translated here: {why_not}")
            continue
        english = {p.get("number"): p for p in chosen["translation"].get("problems", [])}
        for mine, theirs in matches.items():
            if theirs in english and mine not in reused:
                src = english[theirs]
                reused[mine] = {"from_set": owner, "from_number": theirs, "model": chosen.get("model"),
                                **{k: src.get(k, "") for k in ("text_en", "author_en", "translator_note")}}
    return reused, notes
