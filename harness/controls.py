"""Compare our output with the official English edition of a set (a disclosed control).

The official editions are free adaptations, not literal translations, so wording
is never compared automatically. What is compared:
  - number of problems
  - points per problem (against our extractor, which reads them from the Russian)
  - the numbers in each problem, with number words ("forty", "ten") converted
These produce "flags" for a person to review. The full official text is shown
next to ours in the comparison report so meaning can be judged by eye.

Controls are listed in controls.csv and used only for checking, never copied
into our PDFs.
"""

from __future__ import annotations

import csv
import io
import re
import subprocess
import tempfile
import unicodedata
from functools import lru_cache
from pathlib import Path

from pypdf import PdfReader

from harness.fetch import fetch

CONTROLS_PATH = Path("controls.csv")

NUMBER_WORDS = {
    "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30,
    "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
    "hundred": 100, "thousand": 1000,
    # plurals, as in "all digits are twos"
    "twos": 2, "threes": 3, "fours": 4, "fives": 5, "sixes": 6, "sevens": 7, "eights": 8, "nines": 9,
    # polygons, as in "nonagon" for "9-gon"
    **{name + end: n for n, name in ((5, "pentagon"), (6, "hexagon"), (7, "heptagon"), (8, "octagon"),
                                    (9, "nonagon"), (10, "decagon")) for end in ("", "s", "al")},
}
# Russian polygons, by stem: "девятиугольника" -> 9.
RUSSIAN_POLYGONS = re.compile(r"(пяти|шести|семи|восьми|девяти|десяти)угольн\w*", re.I)
POLYGON_SIDES = {"пяти": 5, "шести": 6, "семи": 7, "восьми": 8, "девяти": 9, "десяти": 10}
# "one" and 0/1 are left out: "one" is everywhere ("one plane", "one of them")
# and would make every comparison noisy.
IGNORED = {"0", "1"}


def load_controls() -> dict[str, dict]:
    if not CONTROLS_PATH.exists():
        return {}
    with CONTROLS_PATH.open(encoding="utf-8") as f:
        return {r["set_id"]: r for r in csv.DictReader(f)}


# Russian number words, in all their case forms, so the Russian baseline knows that
# "двух чаш" has a 2 in it (else an English "two pans" looks added).
RUSSIAN_NUMBER_WORDS = {w: n for n, forms in {
    2: "два две двух двум двумя", 3: "три трёх трех трём трем тремя",
    4: "четыре четырёх четырех четырём четырем четырьмя", 5: "пять пяти пятью",
    6: "шесть шести шестью", 7: "семь семи семью", 8: "восемь восьми восемью",
    9: "девять девяти девятью", 10: "десять десяти десятью",
}.items() for w in forms.split()}
# The digit as a noun: "все цифры — двойки".
RUSSIAN_NUMBER_WORDS.update({stem + end: n for n, stem in ((2, "двойк"), (3, "тройк"), (4, "четвёрк"), (5, "пятёрк"))
                             for end in ("а", "и", "у", "ой", "е", "ек", "ам", "ами", "ах")})


def numbers_in(text: str, ignore: frozenset | set = IGNORED, russian_words: bool = False) -> list[str]:
    """Digits plus English number words, and Russian ones if asked, ignoring 0 and 1 by
    default. LaTeX commands are dropped first."""
    text = re.sub(r"\\[A-Za-z]+", " ", text)
    if russian_words:
        text = RUSSIAN_POLYGONS.sub(lambda m: f" {POLYGON_SIDES[m.group(1).lower()]} ", text)
        text = re.sub(r"[А-Яа-яЁё]+", lambda m: f" {RUSSIAN_NUMBER_WORDS[m.group(0).lower()]} "
                      if m.group(0).lower() in RUSSIAN_NUMBER_WORDS else m.group(0), text)
    words = re.sub(r"[A-Za-z]+", lambda m: f" {NUMBER_WORDS[m.group(0).lower()]} "
                   if m.group(0).lower() in NUMBER_WORDS else " ", text)
    return [n for n in re.findall(r"\d+", words) if n not in ignore]


@lru_cache(maxsize=None)
def read_control(url: str, level: str | None = None) -> dict:
    """Problems and stated points from an official English PDF.
    `level` picks the junior or senior paper when one file holds both (turgor.ru editions)."""
    data = fetch(url)
    text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)
    text = unicodedata.normalize("NFKC", text)  # "diﬀerent" -> "different"
    table = _read_points_column(data, level)  # turgor.ru editions; returns nothing for other layouts
    if len(table["problems"]) >= 2:
        return table

    points = []
    note = re.search(r"worth\s+([\d,\sand]+?)\s+points", text)
    if note:
        points = [int(x) for x in re.findall(r"\d+", note.group(1))]
    body = text.split("Note:")[0]

    # O-level editions: "1. Text", points in a "worth 3, 4 and 5 points" note.
    # A-level editions: "1 [4] Text", or "5 Text ... (a) [2] ... (b) [6] ..." for parts.
    problems = _split(body, r"^\s*(\d{1,2})\.\s")
    if len(problems) < 2:
        problems = _split(body, r"^(\d{1,2})(?=\s+(?:\[\d+\]\s+\S|[A-Z]))")  # "1 [4] 100 Queens..."
        points = []
        for p in problems:
            stated = re.match(r"\[(\d+)\]\s*", p["text"])
            parts = [int(x) for x in re.findall(r"\([a-z]\)\s*\[(\d+)\]", p["text"])]
            if stated:
                p["text"] = p["text"][stated.end():]
            points.append(int(stated.group(1)) if stated else sum(parts) or None)
    return {"problems": problems, "points": points}


PAPER_HEADING = re.compile(r"^\s*(Junior|Senior)\s+[AO]-Level\b", re.M | re.I)
NUMBERED = re.compile(r"^(?P<pre>\s{6,})(?P<num>\d{1,2})\.(?=\s|$)")
CELL = re.compile(r"^(?P<pre>\s*)(?P<points>\d{1,2})(?=\s{2,}|\s*$)")  # a number in the "points" column


def _read_points_column(data: bytes, level: str | None) -> dict:
    """turgor.ru English editions (37th tournament on): both age groups in one file, a
    "points | problems" table, points in the left column next to each problem or part.
    Read with pdftotext -layout, which keeps the columns apart."""
    with tempfile.NamedTemporaryFile(suffix=".pdf") as tmp:
        tmp.write(data)
        tmp.flush()
        text = subprocess.run(["pdftotext", "-layout", tmp.name, "-"], capture_output=True,
                              text=True, check=True).stdout
    text = unicodedata.normalize("NFKC", text)
    # Some editions (42nd fall) map the letter f to a form feed: "o\ff one" = "of one".
    text = re.sub(r"(?<=[A-Za-z])\f|\f(?=[a-z])", "f", text)
    headings = list(PAPER_HEADING.finditer(text))
    if level and headings:
        mine = [i for i, h in enumerate(headings) if h.group(1).lower() == level]
        if not mine:
            return {"problems": [], "points": []}
        i = mine[0]
        text = text[headings[i].start(): headings[i + 1].start() if i + 1 < len(headings) else len(text)]
    lines = text.replace("\f", "\n").split("\n")
    first = next((m for m in map(NUMBERED.match, lines) if m and m.group("num") == "1"), None)
    if not first:
        return {"problems": [], "points": []}
    num_col = len(first.group("pre"))
    problems, points, expected, last_cell = [], [], 1, None
    for line in lines:
        cell = CELL.match(line)
        if cell and len(cell.group("pre")) < num_col - 2:
            line = " " * cell.end() + line[cell.end():]
        else:
            cell = None
        start = NUMBERED.match(line)
        if start and int(start.group("num")) == expected and abs(len(start.group("pre")) - num_col) <= 2:
            problems.append({"number": expected, "text": line[start.end():]})
            points.append(0)
            expected += 1
        elif problems and line.strip() and not cell and len(line) - len(line.lstrip()) < num_col - 2:
            # Text starting left of the problem numbers is a footnote; its marker isn't points.
            if last_cell is not None:
                points[-1] -= last_cell
            break
        elif problems:
            problems[-1]["text"] += " " + line
        if cell and problems:
            points[-1] += int(cell.group("points"))
        if cell or line.strip():  # a cell alone on its line may be a footnote marker
            last_cell = int(cell.group("points")) if cell and not line.strip() else None
    for p in problems:
        p["text"] = re.sub(r"(\w)- (?=[a-z])", r"\1", re.sub(r"\s+", " ", p["text"])).strip()
    return {"problems": problems, "points": points if all(points) else []}


def _split(body: str, start_pattern: str) -> list[dict]:
    """Split at numbered starts, keeping only 1, 2, 3... in order, so stray numbers
    (page numbers, footnote marks) don't split problems."""
    kept, expected = [], 1
    for m in re.finditer(start_pattern, body, re.M):
        if int(m.group(1)) == expected:
            kept.append(m)
            expected += 1
    problems = []
    for i, m in enumerate(kept):
        end = kept[i + 1].start() if i + 1 < len(kept) else len(body)
        chunk = re.sub(r"-\n(?=[a-z])", "", body[m.end(): end])  # rejoin "con-\nnected"
        chunk = re.sub(r"\s*\d?\s*Courtesy of [A-Z][a-z]+ [A-Z][a-z]+\s*$", "", chunk)
        problems.append({"number": int(m.group(1)), "text": re.sub(r"\s+", " ", chunk).strip()})
    return problems


def _number_gaps(ours_text: str, official_text: str, russian_words: bool = False) -> tuple[set, set]:
    """Numbers in ours but not theirs, and in theirs but not ours. Tolerant both ways,
    because the official PDF flattens superscripts (100^{100} -> "100100")."""
    ours, theirs = numbers_in(ours_text, russian_words=russian_words), numbers_in(official_text)
    return {x for x in ours if x not in " ".join(theirs)}, {x for x in theirs if x not in "".join(ours)}


def compare(set_id: str, extracted: dict, translated: list[dict]) -> tuple[list[str], dict | None]:
    """Return (flags, control) for one set. No control -> no flags, control None.

    Official editions can be free adaptations with their own points and wording
    (2009 A-level: different points, "the other 9 jars"). So the Russian source is
    run through the same comparison as a baseline, and only differences that our
    translation adds are flagged. The baseline is returned as known_differences.
    """
    entry = load_controls().get(set_id)
    if not entry:
        return [], None
    control = read_control(entry["control_url"], set_id.rsplit("-", 1)[-1])
    flags, known = [], []

    if len(control["problems"]) != len(extracted["problems"]):
        flags.append(f"control has {len(control['problems'])} problems, source has {len(extracted['problems'])}")
    ours_points = [p["points"] for p in extracted["problems"]]
    if control["points"] and control["points"] != ours_points:
        # Points come from our extraction, so a mismatch is only "known" if a check of
        # the source page confirmed exactly these points (controls.csv: source_points_checked).
        checked = [int(x) for x in (entry.get("source_points_checked") or "").split()]
        message = f"points differ: official {control['points']}, ours (from the Russian) {ours_points}"
        (known if checked == ours_points else flags).append(message)

    official = {p["number"]: p["text"] for p in control["problems"]}
    russian = {p["number"]: p["text_ru"] for p in extracted["problems"]}
    for p in translated:
        n = p.get("number")
        if n not in official:
            continue
        there, here = _number_gaps(p.get("text_en", ""), official[n])
        # Russian number words excuse a number our English has and the official doesn't
        # ("двух чаш" -> "two pans"), but never demand one: "каждые два города" may fairly
        # become "every pair of towns". The digit check in translate.py covers lost digits.
        base_there, _ = _number_gaps(russian.get(n, ""), official[n], russian_words=True)
        _, base_here = _number_gaps(russian.get(n, ""), official[n])
        if base_there or base_here:
            known.append(f"problem {n}: the Russian and the official edition differ in numbers "
                         f"(Russian only {sorted(base_there)}, official only {sorted(base_here)})")
        added = there - base_there
        # A number our English spells out ("no two of which are equal" for "среди которых нет
        # одинаковых") is a wording choice, not a changed number: noted, not flagged. A digit
        # we add is flagged, and so is any number of theirs we lack (below).
        digits = set(numbers_in(re.sub(r"[A-Za-z]+", " ", p.get("text_en", ""))))
        worded = {x for x in added if x not in digits}
        if worded:
            known.append(f"problem {n}: ours spells out numbers the official wording doesn't use: {sorted(worded)}")
        if added - worded:
            flags.append(f"problem {n}: numbers in ours but not the official text: {sorted(added - worded)}")
        if here - base_here:
            flags.append(f"problem {n}: numbers in the official text but not ours: {sorted(here - base_here)}")
    return flags, {**control, "known_differences": known}
