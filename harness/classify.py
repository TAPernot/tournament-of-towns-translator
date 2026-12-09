"""Classification rules: archive wording -> round / variant / level.

Kept in one place so a changed requirement (e.g. a different folder layout)
is a one-file edit. See DECISIONS.md for why the mapping looks like this.
"""

import re
from typing import Optional

# Checked in order; first match wins. Phrases include "вариант" so that
# "Тренировочный тур" (a separate training round in early years) isn't
# mistaken for the basic variant.
ROUND_RULES = [
    ("осенн", "fall"),      # осенний / осеннего ("autumn")
    ("осень", "fall"),
    ("весенн", "spring"),   # весенний / весеннего ("spring")
    ("весна", "spring"),
    ("fall round", "fall"),
    ("spring round", "spring"),
    # 4th Tournament (1982-83) only says "first round" / "second round".
    # Kept as-is rather than guessing the season.
    ("первый тур", "round1"),
    ("второй тур", "round2"),
]

VARIANT_RULES = [
    ("базовый вариант", "basic"),
    ("тренировочный вариант", "basic"),
    ("подготовительный вариант", "basic"),
    ('вариант "л"', "basic"),       # 4th Tournament: "Л" = лёгкий (easy)
    ("o-level", "basic"),
    ("сложный вариант", "advanced"),
    ("основной вариант", "advanced"),
    ('вариант "т"', "advanced"),    # 4th Tournament: "Т" = трудный (hard)
    ("a-level", "advanced"),
]

# Russia moved from 10 to 11 school years, so older tournaments use
# 7-8 / 9-10 for the same two age groups. "Or equivalent" in the spec
# covers this: the younger group is junior, the older group is senior.
LEVEL_RULES = {
    "6-7-8": "junior",
    "7-8": "junior",
    "8-9": "junior",
    "9-10": "senior",
    "10-11": "senior",
}

RU_MONTHS = {
    "января": 1, "февраля": 2, "марта": 3, "апреля": 4, "мая": 5, "июня": 6,
    "июля": 7, "августа": 8, "сентября": 9, "октября": 10, "ноября": 11, "декабря": 12,
}


def _first_match(text: str, rules) -> Optional[str]:
    text = text.lower()
    for phrase, value in rules:
        if phrase in text:
            return value
    return None


def round_of(text: str) -> Optional[str]:
    return _first_match(text, ROUND_RULES)


def variant_of(text: str) -> Optional[str]:
    return _first_match(text, VARIANT_RULES)


def level_of(classes: str) -> Optional[str]:
    return LEVEL_RULES.get(re.sub(r"\s", "", classes))


def level_in_heading(text: str) -> Optional[str]:
    """Find '7-8 кл.' / '10 - 11 классы' in a section heading. None if absent or both."""
    found = {level_of(m.group(1)) for m in re.finditer(r"(\d{1,2}(?:\s*-\s*\d{1,2})+)\s*кл", text)}
    found.discard(None)
    return found.pop() if len(found) == 1 else None


def date_of(text: str) -> Optional[str]:
    """Find a Russian date like '18 октября 2009' and return ISO '2009-10-18'."""
    match = re.search(r"(\d{1,2})\s+(" + "|".join(RU_MONTHS) + r")\s+(\d{4})", text.lower())
    if not match:
        return None
    day, month, year = int(match.group(1)), RU_MONTHS[match.group(2)], int(match.group(3))
    return f"{year:04d}-{month:02d}-{day:02d}"
