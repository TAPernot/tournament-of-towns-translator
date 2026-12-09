"""Rule-based extraction for Russian PDF sets typeset in LaTeX (e.g. os31sl.pdf).

One PDF can hold both age groups, one per page or more:

    ТРИДЦАТЬ ПЕРВЫЙ ТУРНИР ГОРОДОВ
    Осенний тур,
    8 – 9 классы, сложный вариант, 25 октября 2009 г.
    (Итог подводится по трём задачам, ...)
     баллы   задачи
             1.   В 10 одинаковых кувшинов было разлито молоко — ...
       4          выбрать кувшин и ...
                                                            Е.Н.Горинов
             5.   Из гирек весами 1 г, 2 г, . . . , N г ...
       2     а)   это можно сделать, если ...
       7     б)   если это можно сделать, то ...

Text comes from poppler's `pdftotext -layout`, which keeps the columns (pypdf
runs words together on these files). Code reads the structure: which pages
belong to which age group, problem numbers, points (per part when there are
parts), authors and the scoring rule.

What text extraction cannot keep is the typesetting of formulas: b² comes out
as "b2", and an underbrace as stray fragments. So the page images are kept
too, and the translation step sends them to the model as the reference for
formulas. Fragments that can't be read as text are flagged, not guessed.
"""

from __future__ import annotations

import re
import subprocess
import tempfile
import unicodedata
from pathlib import Path

from harness import classify
from harness.extract_html import CLASSES, _join_lines

LEVEL_CLASSES = {"junior": {"8-9", "7-8", "6-8"}, "senior": {"10-11", "9-10"}}
# The text usually follows the number; a problem with parts can have the number alone
# on its line and the text on the "а)" line below (36th Tournament, 2015).
PROBLEM = re.compile(r"^(?P<pre>\s*)(?P<num>\d{1,2})\.(?:(?:\s{2,}|\s(?=[А-ЯЁA-Z]))(?P<text>\S.*))?\s*$")
_NAME = r"[А-ЯЁ][а-яё]+(?:-[А-ЯЁ][а-яё]+)?\s+[А-ЯЁ][а-яё]+(?:-[А-ЯЁ][а-яё]+)?"
NAMES = re.compile(rf"^\s*(?P<names>{_NAME}(?:,\s*{_NAME})*)(?:\s{{3,}}[A-Z](?:\s+[A-Z])*)?\s*$")
PART = re.compile(r"^(?P<pre>\s*)(?P<part>[абвгде])\)(?:\s{2,}|\s(?=\S))(?P<text>\S.*)$")
BODY_START = re.compile(r"^\s*баллы\s+задачи")


def pdf_pages(pdf_path: Path) -> list[str]:
    """Text of each page, keeping the layout columns."""
    out = subprocess.run(["pdftotext", "-layout", str(pdf_path), "-"], capture_output=True, text=True, check=True)
    # NFC: pdftotext writes "ё" as "е" + a combining diaeresis (U+0308); join them back.
    text = unicodedata.normalize("NFC", out.stdout)
    return text.split("\f")[:-1] if text.endswith("\f") else text.split("\f")


def page_images(pdf_path: Path, pages: list[int], out_dir: Path, dpi: int = 100) -> list[Path]:
    """Greyscale PNG of each source page (1-based numbers), for the model and for people."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for n in pages:
        target = out_dir / f"source-page-{n}"
        subprocess.run(["pdftoppm", "-png", "-gray", "-r", str(dpi), "-f", str(n), "-l", str(n),
                        "-singlefile", str(pdf_path), str(target)], check=True)
        paths.append(target.with_suffix(".png"))
    return paths


def _classes(page_text: str) -> str | None:
    head = page_text[:600].replace("–", "-")
    m = CLASSES.search(head)
    return f"{m.group(1)}-{m.group(2)}" if m else None


def pages_for(pages: list[str], level: str) -> list[int]:
    """1-based page numbers belonging to one age group. A page without its own
    heading continues the previous page's group."""
    owner, result = None, []
    for i, text in enumerate(pages, start=1):
        classes = _classes(text)
        if classes:
            owner = next((lv for lv, groups in LEVEL_CLASSES.items() if classes in groups), None)
        if owner == level and text.strip():
            result.append(i)
    return result


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def extract(page_texts: list[str], set_id: str = "") -> dict:
    """Structured problems from the pages of one age group."""
    lines = "\n".join(page_texts).replace("\r", "").split("\n")
    warnings: list[str] = []

    body_start = next((i for i, l in enumerate(lines) if BODY_START.match(l)), None)
    if body_start is None:
        raise ValueError(f"{set_id}: no 'баллы задачи' line, layout not recognised")
    header_text = _join_lines([l for l in lines[:body_start] if l.strip()]).replace("–", "-")
    classes = CLASSES.search(header_text)
    scoring = re.search(r"\((Итог[^)]*)\)", header_text)
    result = {
        "set_id": set_id, "header_ru": header_text,
        "round": classify.round_of(header_text), "variant": classify.variant_of(header_text),
        "classes": f"{classes.group(1)}-{classes.group(2)}" if classes else None,
        "date": classify.date_of(header_text),
        "scoring_note_ru": scoring.group(1).strip() if scoring else None,
    }

    body = lines[body_start + 1:]
    first = next((PROBLEM.match(l) for l in body if PROBLEM.match(l)), None)
    if not first:
        raise ValueError(f"{set_id}: no numbered problems found")
    num_col = len(first.group("pre"))     # where "1." starts
    with_text = next((m for m in map(PROBLEM.match, body) if m and m.group("text")), None)
    text_col = with_text.start("text") if with_text else num_col + 5  # where problem text starts

    problems: list[dict] = []
    current: dict | None = None

    def finish():
        if not current:
            return
        rows = current.pop("_rows")
        current.pop("_part", None)
        while rows and not rows[-1][1].strip():
            rows.pop()
        # The author is the last line, right-aligned well past the text column. A long list
        # of names reaches further left, so an indented line that is only names also counts
        # (figure labels such as "A  B" may sit on the same line; they are dropped).
        names = NAMES.match(rows[-1][1]) if rows else None
        if rows and _indent(rows[-1][1]) > text_col + 25:
            # "(А.Грибалко)" in the 30th autumn sheet: the brackets are layout, not part of the name.
            current["author_ru"] = re.sub(r"^\((.+)\)$", r"\1", rows.pop()[1].strip())
        elif names and _indent(rows[-1][1]) > text_col + 5:
            rows.pop()
            current["author_ru"] = names.group("names")
        else:
            current["author_ru"] = ""
            warnings.append(f"problem {current['number']}: no author line found")
        odd = [r[1].strip() for r in rows if r[1].strip() and _indent(r[1]) > text_col + 10]
        if odd:
            warnings.append(f"problem {current['number']}: layout fragments that are probably part of a "
                            f"formula: {odd}; the page image is the reference")
        current["text_ru"] = _join_lines([r[1] for r in rows])
        current["points"] = sum(current["part_points"].values()) if current["part_points"] else current["points"]
        if current["points"] is None:
            warnings.append(f"problem {current['number']}: no points found")
        problems.append(current)

    for line in body:
        if not line.strip():
            continue
        # Split off the left "баллы" column.
        left, rest = line[:num_col], line[num_col:]
        points = int(left) if left.strip().isdigit() else None
        if left.strip() and points is None:
            rest = line  # not a points column after all; keep the whole line
        rest = " " * num_col + rest

        start, part = PROBLEM.match(rest), PART.match(rest)
        if start and abs(len(start.group("pre")) - num_col) <= 2:
            finish()
            current = {"number": int(start.group("num")), "points": points, "part_points": {}, "_rows": [],
                       "_part": None}
            if start.group("text"):
                current["_rows"].append((None, " " * text_col + start.group("text")))
            continue
        if current is None:
            continue
        if part and abs(len(part.group("pre")) - num_col) <= 2:
            name = part.group("part")
            if points is not None:
                current["part_points"][name] = points
            current["_part"] = name
            current["_rows"].append((name, " " * text_col + f"{name}) " + part.group("text")))
            continue
        # A points value on a continuation line belongs to the part being read, if any
        # ("а) ..." then "3" on the next line), otherwise to the problem.
        if points is not None and current["_part"] and current["_part"] not in current["part_points"]:
            current["part_points"][current["_part"]] = points
        elif points is not None and current["points"] is None and not current["part_points"]:
            current["points"] = points
        if rest.strip():
            current["_rows"].append((None, rest))
    finish()

    numbers = [p["number"] for p in problems]
    if numbers != list(range(1, len(problems) + 1)):
        warnings.append(f"problem numbers are not 1..N in order: {numbers}")
    for p in problems:
        if not p["part_points"]:
            del p["part_points"]
    # As for HTML sheets: no author on any problem means the sheet gives none (34th spring).
    info = []
    if problems and all(not p["author_ru"] for p in problems):
        warnings = [w for w in warnings if not w.endswith(": no author line found")]
        info.append("the source gives no author for any problem")
    return {**result, "problems": problems, "notes_ru": None, "warnings": warnings,
            "info": result.get("info", []) + info}


def extract_file(pdf_path: Path, level: str, set_id: str = "") -> tuple[dict, list[int]]:
    pages = pdf_pages(pdf_path)
    own = pages_for(pages, level)
    if not own:
        raise ValueError(f"{set_id}: no page in the PDF is headed for the {level} classes")
    result = extract([pages[n - 1] for n in own], set_id)
    result["source_pages"] = own
    return result, own


def from_bytes(data: bytes, level: str, set_id: str = "") -> tuple[dict, list[int], Path]:
    """Convenience for callers holding the PDF in memory; returns the temp path for images."""
    tmp = Path(tempfile.mkdtemp(prefix="tot-pdf-")) / "source.pdf"
    tmp.write_bytes(data)
    result, own = extract_file(tmp, level, set_id)
    return result, own, tmp
