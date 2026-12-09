"""Per-set processing steps. Each step reads and writes files in work/<set_id>/,
so any step can be re-run or inspected on its own."""

from __future__ import annotations

import csv
import html as html_lib
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import urldefrag, urljoin

from harness import extract_html, extract_pdf, figures, tex_source
from harness.fetch import decode_html, fetch
from harness.inventory import MANIFEST_PATH, _strip_tags, page_sections

WORK_DIR = Path("work")


def manifest_row(set_id: str) -> dict:
    with MANIFEST_PATH.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["id"] == set_id:
                return row
    raise KeyError(f"{set_id} is not in {MANIFEST_PATH}; run `python run.py inventory` first")


# Where the site's own footer starts (logos, search box, counters). The last section of a
# page runs into it, so without this cut the footer's images look like figures and its
# text ("Дизайн сайта ... MindBridge Group") ends up in the last problem.
SITE_FOOTER = re.compile(r"<!--\s*конец текстового блока|<div id=\"?bottomline|<div id=\"?footer|Дизайн сайта", re.I)


def _drawing_text(pre: str) -> str:
    """A character drawing exactly as written. Not through the HTML parser, which drops the
    spaces at the start of a fragment and so shifts the drawing's first line left."""
    text = html_lib.unescape(re.sub(r"<[^>]+>", "", pre)).replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in text.split("\n")]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines)


def html_to_text(html: str) -> tuple[str, list[str], list[str], list[dict]]:
    """Text of an HTML section that keeps the maths the markup carries.

    The 1980s-2000s pages write powers and indices as <SUP>2</SUP> and <SUB>1</SUB>, and
    ≤ / ≥ as an underlined < or >. Plain text extraction turned "n<SUP>2</SUP>" into "n2",
    silently changing the problem. Powers become ^{...}, indices _{...}.
    Returns (text, warnings for markup that can't be converted safely, figure reasons,
    drawings). Each drawing (an image, or a picture made of characters) is replaced in the
    text by a marker such as ⟦FIG1⟧, so extraction can tell which problem it belongs to;
    figures.py takes the markers out again."""
    if m := SITE_FOOTER.search(html):
        html = html[:m.start()]
    warnings, figures = [], []
    html = re.sub(r"<u>\s*(&lt;|<)\s*</u>", "≤", html, flags=re.I)
    html = re.sub(r"<u>\s*(&gt;|>)\s*</u>", "≥", html, flags=re.I)
    html = re.sub(r"<sup>(.*?)</sup>", lambda m: "^{" + m.group(1).strip() + "}", html, flags=re.I | re.S)
    html = re.sub(r"<sub>(.*?)</sub>", lambda m: "_{" + m.group(1).strip() + "}", html, flags=re.I | re.S)
    # Underlining outside headings marks a symbol we can't name for sure (e.g. "<U>/</U>").
    body = re.sub(r"<h\d[^>]*>.*?</h\d>", "", html, flags=re.I | re.S)
    for m in (m for m in re.finditer(r"<u>(.*?)</u>", body, re.I | re.S) if len(m.group(1).strip()) <= 3):
        warnings.append(f"underlined symbol {m.group(1).strip()!r} in the source: its meaning is not "
                        "converted; check the original")
    if re.search(r"<font[^>]*face=\"?symbol", html, re.I):
        warnings.append("Symbol-font characters in the source (mathematical symbols drawn with a font); "
                        "they are not converted; check the original")
    drawings: list[dict] = []

    def marker(drawing: dict) -> str:
        drawings.append({**drawing, "marker": f"⟦FIG{len(drawings) + 1}⟧"})
        return f" {drawings[-1]['marker']} "

    images = re.findall(r"<img\b[^>]*>", html, re.I)
    if images:
        figures.append(f"{len(images)} image(s) in the HTML source")
    html = re.sub(r"<img\b[^>]*?src\s*=\s*['\"]?([^'\"\s>]+)[^>]*>",
                  lambda m: marker({"kind": "image", "src": m.group(1)}), html, flags=re.I)
    # <PRE> blocks are of three kinds:
    #   - the whole sheet in a fixed-width font (25th, 26th autumn): ordinary text
    #   - a drawing made of characters (2nd, 6th, 7th): a figure, printed as drawn (figures.py) and
    #     taken out of the problem text, where it would reach the translator as "| | - - o"
    #   - a formula laid out over lines, fractions drawn with dashes (12th, 13th, 18th...):
    #     kept in the text, and a warning, because no reading of it is safe without a person
    def replace_pre(m: re.Match) -> str:
        pre = m.group(1)
        if re.search(r"задач", pre, re.I) or len(re.findall(r"^\s*\d{1,2}\.\s", pre, re.M)) >= 2:
            return m.group(0)
        chars = [c for c in _strip_tags(pre) if not c.isspace()]
        if not chars:
            return m.group(0)
        drawn = sum(c in DRAWING_CHARS for c in chars) / len(chars)
        # Formulas have relation or operation signs (=, +, <); the drawings in the archive never do.
        if not FORMULA_SIGNS.intersection(chars) and drawn >= 0.85:
            figures.append("a diagram drawn with text characters (<PRE>) in the HTML source")
            return marker({"kind": "text", "text": _drawing_text(pre)})
        warnings.append("a formula laid out over several lines with text characters (<PRE>, e.g. fractions "
                        "drawn with dashes); it can't be read reliably; check the original")
        return m.group(0)
    html = re.sub(r"<pre\b[^>]*>(.*?)</pre>", replace_pre, html, flags=re.I | re.S)
    return _strip_tags(html), warnings, figures, drawings


DRAWING_CHARS = set("|-_/\\o*.#^v()[]:XxОоМ")
FORMULA_SIGNS = set("=+<>≤≥")
FIGURE_WORDS = re.compile(r"рис\.|рисун|чертеж|чертёж|изображ[её]н[а-я]* на", re.I)


def find_figures(result: dict, html: str | None = None, pdf: Path | None = None,
                 pages: list[int] | None = None) -> list[str]:
    """Reasons to think the set has a figure: an image in the HTML section, an image on
    the PDF pages, or a problem that refers to a figure ("рис.", "на рисунке")."""
    found = []
    if html:
        images = re.findall(r"<img\b[^>]*>", html, re.I)
        if images:
            found.append(f"{len(images)} image(s) in the HTML source")
    if pdf and pages:
        listing = subprocess.run(["pdfimages", "-list", "-f", str(min(pages)), "-l", str(max(pages)), str(pdf)],
                                 capture_output=True, text=True).stdout.splitlines()[2:]
        if listing:
            found.append(f"{len(listing)} image(s) on the PDF page(s)")
    for p in result.get("problems", []):
        m = FIGURE_WORDS.search(p.get("text_ru", ""))
        if m:
            found.append(f"problem {p['number']} refers to a figure ({m.group(0)!r})")
    return found


def extract(set_id: str) -> dict:
    """Read the source for one set and save its structured problems."""
    row = manifest_row(set_id)
    out = WORK_DIR / set_id
    out.mkdir(parents=True, exist_ok=True)
    if row["source_format"] == "html_text":
        url, _ = urldefrag(row["source_url"])
        # Sections are located by position, because some anchors on the site are duplicated or misspelt.
        section = page_sections(decode_html(fetch(url)))[int(row["source_section"])]
        source_text, markup_warnings, html_figures, drawings = html_to_text(section["html"])
        result = extract_html.extract(source_text, set_id)
        result["warnings"] += markup_warnings
        result["figure_crops"] = figures.place_html_drawings(result, drawings, url, out)
    elif row["source_format"] in ("pdf_ru", "tex_ru"):
        if row["source_format"] == "tex_ru":  # compiled to PDF in code (tex_source.py)
            pdf = tex_source.compile_pdf(fetch(row["source_url"]), out)
        else:
            pdf = out / "source.pdf"
            pdf.write_bytes(fetch(row["source_url"]))
        pages = extract_pdf.pdf_pages(pdf)
        own = extract_pdf.pages_for(pages, row["level"])
        if not own:
            raise ValueError(f"{set_id}: no page in the PDF is headed for the {row['level']} classes")
        # Labels of a figure beside the text would otherwise run into the problem ("... точ- F E").
        label_warnings = []
        for n in own:
            pages[n - 1], found = figures.text_without_figures(pdf, n, pages[n - 1])
            label_warnings += found
        source_text = "\f".join(pages[n - 1] for n in own)
        result = extract_pdf.extract([pages[n - 1] for n in own], set_id)
        result["warnings"] += label_warnings
        result["source_pages"] = own
        # Formulas don't survive text extraction (b² -> "b2"), so the model also sees the page.
        result["page_images"] = [str(p) for p in extract_pdf.page_images(pdf, own, out)]
        result["figure_crops"] = figures.crop_pdf_figures(pdf, own, out)
    else:
        raise NotImplementedError(f"{set_id}: extraction for {row['source_format']} is not built yet")

    # Figures are copied from the source (figures.py); these reasons are cross-checked at render.
    result["figures"] = (html_figures if row["source_format"] == "html_text" else []) + find_figures(
        result, None, pdf if row["source_format"] in ("pdf_ru", "tex_ru") else None, result.get("source_pages"))
    result["warnings"] += [f"figure: {f}" for f in result["figures"]]


    # Cross-check against the inventory, which classified the set independently.
    result.setdefault("info", [])
    for field, expected in (("round", row["round"]), ("variant", row["variant"]), ("date", row["date"])):
        found = result.get(field) or ""
        if found == (expected or ""):
            continue
        if field == "date" and found and expected:
            # The sheet and the archive index disagree (30th spring: sheet 1 March 2009,
            # index 22 February). The sheet is the primary source, so its date is printed;
            # the difference is recorded, not hidden.
            result["info"].append(f"date: the sheet says {found}, the archive index says {expected}; "
                                  "the sheet's date is used")
        elif field == "date" and found:
            # 37th tournament on: the index links PDFs with no date beside them.
            result["info"].append(f"date: the archive index gives none; the sheet's date {found} is used")
        elif field == "date" and not found:
            result["info"].append(f"date: the sheet gives none; the archive index says {expected!r}")
        elif re.search(r"\b(rule|review):", row.get("notes") or ""):
            # The manifest's value was decided and recorded when the ambiguous rows were
            # resolved (DECISIONS.md), e.g. the 9th Tournament's "training round" = spring basic.
            result["info"].append(f"{field}: page says {found!r}; manifest says {expected!r} by a recorded "
                                  f"decision ({row['notes'][:80]}...)")
        else:
            result["warnings"].append(f"{field}: page says {found!r}, manifest says {expected!r}")
    if row["source_problem_count"] and int(row["source_problem_count"]) != len(result["problems"]):
        result["warnings"].append(
            f"problem count {len(result['problems'])} differs from inventory count {row['source_problem_count']}")
    elif not row["source_problem_count"] and result["problems"]:
        # PDFs (and the few HTML sections the inventory couldn't count) are counted here:
        # a PDF often holds both levels, so only the extraction knows this set's share.
        from harness.render import update_manifest  # render imports this module
        update_manifest(set_id, {"source_problem_count": len(result["problems"])})

    (out / "source.txt").write_text(source_text, encoding="utf-8")
    (out / "extracted.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result
