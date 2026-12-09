"""Rule-based extraction for the plain-text HTML sets (roughly 2000-2010).

These pages are fixed-width text laid out like a printed sheet:

    баллы задачи
          1. Можно ли  квадрат разрезать на 9 квадратов и раскрасить
      3      их так,  чтобы получились 1 белый,  3 серых и 5  черных
             ...
                                                        (Н.И.Авилов)

- The left column ("баллы", points) holds the point value, usually on the
  problem's second line, so it gets mixed into the text if read naively.
- Words are hyphenated across line breaks ("вы-" / "брали").
- The author is in brackets, right-aligned on its own line.
- Some years put points inline instead: "1. [3 балла] ...".

The layout is regular enough that code can read it reliably, so no model
call is needed here. The model is only used for translation.
"""

from __future__ import annotations

import re

from harness import classify

POINTS_COLUMN = 6  # characters reserved for the left "баллы" column
PROBLEM_START = re.compile(r"^\s*(\d{1,2})\.\s+(.*)$")
INLINE_POINTS = re.compile(r"^\[(\d{1,2})\s*балл\w*\]\s*")
AUTHOR_LINE = re.compile(r"^\s{20,}\(([^()]+)\)\s*$")
# "8-9 классы", and on older sheets "9-10 кл." or "6-7-8 кл." (first and last grade are kept).
CLASSES = re.compile(r"(\d{1,2})\s*-\s*(?:\d{1,2}\s*-\s*)?(\d{1,2})\s+кл(?:асс|\.)")
# Russian particles written with a real hyphen ("какой-нибудь"); keep the
# hyphen if a line break falls just before one of these.
HYPHEN_PARTICLES = ("нибудь", "либо", "то", "таки", "ка", "де")
# Lines inside a problem that should start on a new line (enumerations).
LIST_ITEM = re.compile(r"^\s*(\d\)|[а-еa-e]\))")


def _join_lines(lines: list[str]) -> str:
    """Join wrapped lines into one paragraph, undoing end-of-line hyphenation."""
    text = ""
    for raw in lines:
        line = re.sub(r"\s+", " ", raw).strip()
        if not line:
            continue
        if not text:
            text = line
        elif LIST_ITEM.match(line):
            text += "\n" + line
        elif re.search(r"[А-Яа-яЁёA-Za-z]-$", text) and (word := re.match(r"[а-яё]+", line)):
            if word.group(0) in HYPHEN_PARTICLES:
                text += line          # real hyphen: "какой-" + "нибудь"
            else:
                text = text[:-1] + line  # line-break hyphen: "вы-" + "брали"
        else:
            text += " " + line
    return text


def _parse_header(header_lines: list[str]) -> dict:
    text = _join_lines(header_lines)
    classes = CLASSES.search(text)
    scoring = re.search(r"\((Итог[^)]*)\)", text)
    return {
        "header_ru": text,
        "round": classify.round_of(text),
        "variant": classify.variant_of(text),
        "classes": f"{classes.group(1)}-{classes.group(2)}" if classes else None,
        "date": classify.date_of(text),
        "scoring_note_ru": scoring.group(1).replace("_", "").strip() if scoring else None,
    }


# ── Older layout (about 1980-2004): "Задача N.(points)" headings ─────────────
#
#     Задача 1.(8)
#     Дана бесконечная клетчатая бумага ...
#     А. Г. Печковский, И. В. Итенберг
#     Задача 3.(2+3+4)          <- points per part (а, б, в)
#
# Variants seen in the archive (all 160 sets checked): "Задача N. (4)", "Задача 2(5) text...",
# no points ("Задача N."), "Задача 1т."/"4л." (4th Tournament), "(*)", and regional
# alternatives "(Москва)" / "(Кроме Москвы)", which repeat a number and are flagged.
ZADACHA = re.compile(r"^\s*Задача\s*(\d{1,2})[тл]?\s*\.?\s*(?:\(([^)]*)\))?\s*(.*)$")
POINTS_SPEC = re.compile(r"^\s*\d{1,2}(\s*\+\s*\d{1,2})*\s*$")
PART_LETTERS = "абвгде"
_NAME = r"(?:[А-ЯЁ]\.\s?){1,2}\s?[А-ЯЁ][а-яё]+(?:-[А-ЯЁ][а-яё]+)?"
_WHO = rf"(?:{_NAME}|[Фф]ольклор)"
_PLACE = r"[А-ЯЁ][а-яё]+(?:-[А-ЯЁ][а-яё]+)?"  # a city after a name: "Н. Седракян, Ереван"
OLD_AUTHOR = re.compile(rf"^\(?\s*({_WHO}(?:\s*(?:,|\bи\b)\s*(?:{_WHO}|{_PLACE}))*)\s*\)?\.?\s*$")
EDITOR_NOTE = re.compile(r"^\s*\(.*Ред\.?\s*\)\s*$")  # "(в другом месте было написано ... - Ред.)"
PART_POINTS = re.compile(r"^(\s*)([а-е])\)\s*\((\d{1,2})\)\s*")  # "а)(4) Во всех клетках ..."


def is_zadacha_layout(lines: list[str]) -> bool:
    return any(ZADACHA.match(l) for l in lines)


def _extract_zadacha(lines: list[str]) -> tuple[list[dict], int]:
    """Problems from the older layout, and the index of the first problem line."""
    start = next(i for i, l in enumerate(lines) if ZADACHA.match(l))
    problems, current = [], None
    for line in lines[start:]:
        if m := ZADACHA.match(line):
            if current:
                problems.append(current)
            spec = (m.group(2) or "").strip()
            current = {"number": int(m.group(1)), "points": None, "author_ru": None,
                       "_lines": [m.group(3)] if m.group(3).strip() else []}
            if POINTS_SPEC.match(spec):
                parts = [int(x) for x in spec.split("+")]
                current["points"] = sum(parts)
                if len(parts) > 1:
                    current["part_points"] = dict(zip(PART_LETTERS, parts))
            elif spec:
                current["heading_note_ru"] = spec  # e.g. "Москва", "*": kept, and flagged below
            continue
        if current is not None:
            current["_lines"].append(line)
    if current:
        problems.append(current)
    for p in problems:
        rows = [l for l in p["_lines"] if l.strip() and not set(l.strip()) <= {"-", "="}]
        # An editor's note can follow the author; set it aside, find the author, put it back.
        trailing = []
        while rows and EDITOR_NOTE.match(rows[-1]):
            trailing.insert(0, rows.pop())
        if rows and (who := OLD_AUTHOR.match(rows[-1].strip())):
            p["author_ru"] = who.group(1).strip()
            rows.pop()
        rows += trailing
        # Points given per part inside the text, when the heading has none: "а)(4) ...".
        parts = {}
        for i, line in enumerate(rows):
            if m := PART_POINTS.match(line):
                parts[m.group(2)] = int(m.group(3))
                rows[i] = f"{m.group(1)}{m.group(2)}) " + line[m.end():]
        if parts:
            if p["points"] is None:
                p["points"], p["part_points"] = sum(parts.values()), parts
            elif p.get("part_points") and p["part_points"] != parts:
                p["points_conflict"] = f"heading {p['part_points']}, text {parts}"
        p["_lines"] = rows
    return problems, start


def extract(section_text: str, set_id: str = "") -> dict:
    """Turn one plain-text section into header info plus a list of problems."""
    lines = section_text.replace("\r", "").split("\n")
    warnings: list[str] = []
    if is_zadacha_layout(lines) and not any(re.match(r"^\s*баллы\s+задачи", l) for l in lines):
        return _finish(set_id, lines, *_extract_zadacha(lines), warnings)

    # Header: everything before the "баллы задачи" (points / problems) line.
    body_start = next((i for i, l in enumerate(lines) if re.match(r"^\s*баллы\s+задачи", l)), None)
    if body_start is None:
        # Some years have no points column; the body starts at the first problem.
        body_start = next((i - 1 for i, l in enumerate(lines) if PROBLEM_START.match(l)), 0)
        warnings.append("no 'баллы задачи' line; points must be inline")
    header = _parse_header([l for l in lines[:body_start] if not set(l.strip()) <= {"-"}])

    problems: list[dict] = []
    current: dict | None = None
    notes_lines: list[str] = []
    in_notes = False

    def finish(problem):
        if problem:
            problem["text_ru"] = _join_lines(problem.pop("_lines"))
            problems.append(problem)

    for line in lines[body_start + 1:]:
        if re.match(r"^\s*Примечани", line):  # a note at the end of the sheet
            finish(current)
            current, in_notes = None, True
        if in_notes:
            notes_lines.append(line)
            continue

        if author := AUTHOR_LINE.match(line):
            if current:
                current["author_ru"] = author.group(1).strip()
            continue

        left, rest = line[:POINTS_COLUMN], line[POINTS_COLUMN:]
        points_here = int(left.strip()) if left.strip().isdigit() else None

        if start := PROBLEM_START.match(rest if points_here is not None else line):
            finish(current)
            current = {"number": int(start.group(1)), "points": points_here,
                       "author_ru": None, "_lines": []}
            body = start.group(2)
            if inline := INLINE_POINTS.match(body):
                current["points"] = int(inline.group(1))
                body = body[inline.end():]
            current["_lines"].append(body)
            continue

        if current is None:
            continue
        if points_here is not None and current["points"] is None:
            current["points"] = points_here
            current["_lines"].append(rest)
        else:
            current["_lines"].append(line)
    finish(current)
    notes = _join_lines(notes_lines) if notes_lines else None
    return _checked(set_id, header, problems, notes, warnings)


def _finish(set_id: str, lines: list[str], problems: list[dict], start: int, warnings: list[str]) -> dict:
    """Shared ending for the older layout: header, notes at the end, joined text, checks."""
    header = _parse_header([l for l in lines[:start] if not set(l.strip()) <= {"-"}])
    notes = None
    if problems:
        last = problems[-1]["_lines"]
        cut = next((i for i, l in enumerate(last) if re.match(r"^\s*Примечани", l)), None)
        if cut is not None:
            notes, problems[-1]["_lines"] = _join_lines(last[cut:]), last[:cut]
    for p in problems:
        p["text_ru"] = _join_lines(p.pop("_lines"))
    return _checked(set_id, header, problems, notes, warnings)


def _checked(set_id: str, header: dict, problems: list[dict], notes, warnings: list[str]) -> dict:
    """Checks: these become warnings in the manifest, never silent fixes. A field missing
    from every problem means the source doesn't give it (some years have no authors or
    no points): that is a note, not a warning, because there is nothing to lose."""
    info: list[str] = []
    numbers = [p["number"] for p in problems]
    if not problems:
        warnings.append("no problems found: the layout is not recognised")
    elif numbers != list(range(1, len(problems) + 1)):
        warnings.append(f"problem numbers are not 1..N: {numbers}")
    for field, label in (("points", "point value"), ("author_ru", "author")):
        missing = [p["number"] for p in problems if not p.get(field)]
        if problems and len(missing) == len(problems):
            info.append(f"the source gives no {label} for any problem")
        else:
            warnings += [f"problem {n}: no {label} found" for n in missing]
    for p in problems:
        if len(p["text_ru"]) < 30:
            warnings.append(f"problem {p['number']}: text suspiciously short")
        if p.get("points_conflict"):
            warnings.append(f"problem {p['number']}: part points differ between heading and text: "
                            f"{p['points_conflict']}")
        if p.get("heading_note_ru"):
            warnings.append(f"problem {p['number']}: heading says ({p['heading_note_ru']}); "
                            "check whether this is a regional alternative")
    return {"set_id": set_id, **header, "problems": problems, "notes_ru": notes,
            "warnings": warnings, "info": info}
