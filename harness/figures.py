"""Diagrams are preserved: copied from the Russian original into the English PDF.

PDF sources (31st Tournament on, and the compiled 30th autumn TeX):
  1. The page is rendered at 72 dpi (1 pixel = 1 point) and every word is blanked out,
     using the word boxes pdftotext reports. What ink is left is drawing: figures, plus
     thin rules (fraction bars, the line under the heading), which are dropped by size.
  2. Nearby ink is merged into clusters (dashed lines, separate parts of one figure).
  3. Short labels next to a cluster (A, O_1, ω, 100) are pulled back into it, so the crop
     keeps them. Labels with Russian letters can't be translated in a copied figure: the
     set goes to needs_review.
  4. Each cluster belongs to the problem whose number is the last one above (or level
     with) the cluster's middle.
  5. The crop is cut out of the source PDF as a vector PDF (pdftocairo), so it stays sharp,
     and placed under the problem at its original size.

HTML sources:
  - an image file: converted to PNG (sips, macOS) and placed under the problem it follows
  - a drawing made of text characters (<PRE>): printed character for character in a
    fixed-width font. Cyrillic labels are swapped for the Latin letters the translation
    uses (К -> K), and only if the translation really uses those letters.

Anything that can't be placed with confidence goes to needs_review, never guessed.
"""

from __future__ import annotations

import html as html_lib
import json
import math
import re
import shutil
import subprocess
from collections import deque
from pathlib import Path

CYRILLIC = re.compile(r"[А-Яа-яЁё]")
DARK = 200            # grey level below which a pixel counts as ink
CELL = 3              # points per grid cell
MERGE = 4             # cells: ink this close joins one cluster (12 pt)
MIN_WIDTH = 30        # points: narrower clusters are rules or stray marks
MIN_HEIGHT = 40       # points: big brackets in formulas (⌊x/2⌋) are ~30 pt; the smallest figure is 57
LABEL_GAP = 14        # points: a label this close to a cluster belongs to it
LABEL = re.compile(r"^[A-Za-z0-9α-ωΑ-Ω′'·.,()+−\-]{1,6}$")
NUMBER = re.compile(r"^(\d{1,2})\.$")
LABEL_INDENT = 20     # characters: lines starting further right than the text column (~14) may be labels


# ── PDF pages ────────────────────────────────────────────────────────────────

def _words(pdf: Path, page: int) -> tuple[list[dict], float, float]:
    out = subprocess.run(["pdftotext", "-bbox", "-f", str(page), "-l", str(page), str(pdf), "-"],
                         capture_output=True, text=True, check=True).stdout
    size = re.search(r'<page width="([\d.]+)" height="([\d.]+)"', out)
    words = [{"x0": float(a), "y0": float(b), "x1": float(c), "y1": float(d), "text": html_lib.unescape(t)}
             for a, b, c, d, t in re.findall(
                 r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', out)]
    return words, float(size.group(1)), float(size.group(2))


def _ink(pdf: Path, page: int) -> tuple[bytes, int, int]:
    """Greyscale page at 72 dpi, from pdftoppm's PGM output."""
    raw = subprocess.run(["pdftoppm", "-r", "72", "-gray", "-f", str(page), "-l", str(page), str(pdf)],
                         capture_output=True, check=True).stdout
    m = re.match(rb"P5\s+(\d+)\s+(\d+)\s+(\d+)\s", raw)
    width, height = int(m.group(1)), int(m.group(2))
    return raw[m.end():], width, height


def find_on_page(pdf: Path, page: int) -> tuple[list[dict], list[dict]]:
    """Figures on one page as boxes in points (top-left origin), plus the page's words."""
    words, _, _ = _words(pdf, page)
    pixels, width, height = _ink(pdf, page)
    gw, gh = width // CELL + 1, height // CELL + 1
    blank = bytearray(width * height)
    for w in words:  # blank every word (padded by a point)
        for y in range(max(0, int(w["y0"]) - 1), min(height, int(w["y1"]) + 2)):
            row = y * width
            for x in range(max(0, int(w["x0"]) - 1), min(width, int(w["x1"]) + 2)):
                blank[row + x] = 1
    cells = set()
    for y in range(height):
        row = y * width
        for x in range(width):
            if pixels[row + x] < DARK and not blank[row + x]:
                cells.add((x // CELL, y // CELL))
    # Cluster cells that lie within MERGE cells of each other.
    seen, clusters = set(), []
    for start in cells:
        if start in seen:
            continue
        seen.add(start)
        queue, members = deque([start]), []
        while queue:
            cx, cy = queue.popleft()
            members.append((cx, cy))
            for dx in range(-MERGE, MERGE + 1):
                for dy in range(-MERGE, MERGE + 1):
                    n = (cx + dx, cy + dy)
                    if n in cells and n not in seen:
                        seen.add(n)
                        queue.append(n)
        xs, ys = [c[0] for c in members], [c[1] for c in members]
        box = {"x0": min(xs) * CELL, "y0": min(ys) * CELL, "x1": (max(xs) + 1) * CELL, "y1": (max(ys) + 1) * CELL}
        if box["x1"] - box["x0"] >= MIN_WIDTH and box["y1"] - box["y0"] >= MIN_HEIGHT:
            clusters.append(box)
    russian_words = [w for w in words if CYRILLIC.search(w["text"])]
    # Pull in nearby labels (twice, so a label beside a label is caught too).
    for box in clusters:
        box["labels"] = []
        for _ in range(2):
            for w in words:
                near = (w["x1"] >= box["x0"] - LABEL_GAP and w["x0"] <= box["x1"] + LABEL_GAP
                        and w["y1"] >= box["y0"] - LABEL_GAP and w["y0"] <= box["y1"] + LABEL_GAP)
                # Maths in the neighbouring paragraph ("BC", "XAB") also looks like a label; a
                # real label is closer to the figure than to any Russian word on its line.
                to_box = max(box["x0"] - w["x1"], w["x0"] - box["x1"], box["y0"] - w["y1"], w["y0"] - box["y1"], 0)
                in_text = any(r["y1"] > w["y0"] and r["y0"] < w["y1"] and
                              max(r["x0"] - w["x1"], w["x0"] - r["x1"], 0) <= to_box for r in russian_words)
                if near and LABEL.match(w["text"]) and not in_text and w not in box["labels"]:
                    box["labels"].append(w)
                    box.update(x0=min(box["x0"], w["x0"]), y0=min(box["y0"], w["y0"]),
                               x1=max(box["x1"], w["x1"]), y1=max(box["y1"], w["y1"]))
        inside = [w["text"] for w in words if w["x0"] >= box["x0"] - 1 and w["x1"] <= box["x1"] + 1
                  and w["y0"] >= box["y0"] - 1 and w["y1"] <= box["y1"] + 1]
        box["russian"] = [t for t in inside if CYRILLIC.search(t)]
        # Text just outside the figure (an author line above or below it): the crop must stop
        # short of it, or the clipped words stay in the PDF as hidden text.
        box["avoid"] = [{k: w[k] for k in ("x0", "y0", "x1", "y1")} for w in words
                        if not (w["x0"] >= box["x0"] - 1 and w["x1"] <= box["x1"] + 1
                                and w["y0"] >= box["y0"] - 1 and w["y1"] <= box["y1"] + 1)
                        and w["x1"] > box["x0"] - 6 and w["x0"] < box["x1"] + 6
                        and w["y1"] > box["y0"] - 6 and w["y0"] < box["y1"] + 6]
        box["page"] = page
        del box["labels"]
    # Ink with ordinary Russian text inside it is a formula's delimiters or rules drawn across
    # the text, not a figure (44th spring: ⌊x/2⌋ + ⌊x/3⌋ ... between words). One or two
    # Russian words could be a label, which is kept and sent to a person.
    return [b for b in clusters if len(b["russian"]) < 3], words


def problem_tops(words: list[dict]) -> list[tuple[int, float]]:
    """(problem number, y of its "N." mark), from the column where problem numbers sit."""
    marks = [(int(m.group(1)), w) for w in words if (m := NUMBER.match(w["text"]))]
    if not marks:
        return []
    column = min(w["x0"] for _, w in marks if _ == 1) if any(n == 1 for n, _ in marks) else None
    if column is None:
        return []
    tops, expected = [], 1
    for n, w in sorted(marks, key=lambda m: m[1]["y0"]):
        if n == expected and abs(w["x0"] - column) < 6:
            tops.append((n, w["y0"]))
            expected += 1
    return tops


def owner(box: dict, tops: list[tuple[int, float]]) -> int | None:
    middle = (box["y0"] + box["y1"]) / 2
    above = [n for n, y in tops if y <= middle + 4]
    return above[-1] if above else None


def crop_rect(box: dict, margin: float = 2) -> tuple[float, float, float, float]:
    """The area to cut: the box plus a margin, pulled back so it stops 0.5 pt short of any
    text that is not part of the figure (on whichever side needs the smallest cut)."""
    x0, y0, x1, y1 = box["x0"] - margin, box["y0"] - margin, box["x1"] + margin, box["y1"] + margin
    for w in box.get("avoid", []):
        if w["x1"] > x0 and w["x0"] < x1 and w["y1"] > y0 and w["y0"] < y1:
            cuts = {"x0": w["x1"] + 0.5 - x0, "y0": w["y1"] + 0.5 - y0,
                    "x1": x1 - (w["x0"] - 0.5), "y1": y1 - (w["y0"] - 0.5)}
            side = min(cuts, key=cuts.get)
            if side == "x0":
                x0 = w["x1"] + 0.5
            elif side == "y0":
                y0 = w["y1"] + 0.5
            elif side == "x1":
                x1 = w["x0"] - 0.5
            else:
                y1 = w["y0"] - 0.5
    return max(0.0, x0), max(0.0, y0), x1, y1


def crop(pdf: Path, box: dict, out: Path, margin: float = 2) -> Path:
    """Cut the box out of the source page as a vector PDF."""
    x0, y0, x1, y1 = crop_rect(box, margin)
    # pdftocairo takes whole points: round every edge inwards, so the cut never crosses
    # the line crop_rect() drew short of the neighbouring text.
    x, y = math.ceil(x0), math.ceil(y0)
    w, h = math.floor(x1) - x, math.floor(y1) - y
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["pdftocairo", "-pdf", "-f", str(box["page"]), "-l", str(box["page"]), "-r", "72",
                    "-x", str(x), "-y", str(y), "-W", str(w), "-H", str(h),
                    "-paperw", str(w), "-paperh", str(h), "-nocenter", str(pdf), str(out)],
                   check=True, capture_output=True)
    return out


def _hidden_russian(path: Path) -> list[str]:
    """Russian words in the crop's text, visible or not: a crop keeps whole words that only
    touch its edge, clipped out of sight but still in the PDF."""
    from pypdf import PdfReader
    text = PdfReader(path).pages[0].extract_text() or ""
    return sorted({w for w in text.split() if CYRILLIC.search(w)})


def crop_pdf_figures(pdf: Path, pages: list[int], out_dir: Path) -> list[dict]:
    """Find, attach and crop every figure on the set's pages. Returns one record per figure:
    {"number", "kind": "pdf", "path", "width", "height", "russian"}; number is None when no
    problem could be found for it."""
    folder = out_dir / "figures"
    shutil.rmtree(folder, ignore_errors=True)
    found = []
    for page in pages:
        boxes, words = find_on_page(pdf, page)
        tops = problem_tops(words)
        for box in sorted(boxes, key=lambda b: (b["y0"], b["x0"])):
            number = owner(box, tops)
            path = crop(pdf, box, folder / f"figure-{len(found) + 1}.pdf")
            x0, y0, x1, y1 = crop_rect(box)
            found.append({"number": number, "kind": "pdf", "path": str(path), "page": page,
                          "width": math.floor(x1) - math.ceil(x0), "height": math.floor(y1) - math.ceil(y0),
                          "russian": box["russian"] + _hidden_russian(path)})
    return found


def place_html_drawings(result: dict, drawings: list[dict], page_url: str, out_dir: Path) -> list[dict]:
    """Find which problem each marked drawing sits in, take the markers out of the text, and
    save image files as PNG (XeTeX can't read GIF)."""
    from urllib.parse import urljoin

    from harness.fetch import fetch
    folder = out_dir / "figures"
    shutil.rmtree(folder, ignore_errors=True)
    placed = []
    for i, d in enumerate(drawings, 1):
        number = next((p["number"] for p in result["problems"]
                       if d["marker"] in p["text_ru"] or d["marker"] in (p.get("author_ru") or "")), None)
        record = {"number": number, "kind": d["kind"], "russian": []}
        if d["kind"] == "text":
            record["text"] = d["text"]
            record["russian"] = sorted(set(CYRILLIC.findall(d["text"])))
        else:
            folder.mkdir(parents=True, exist_ok=True)
            url = urljoin(page_url, d["src"])
            raw = folder / f"figure-{i}{Path(d['src']).suffix.lower() or '.img'}"
            raw.write_bytes(fetch(url))
            png = folder / f"figure-{i}.png"
            if raw.suffix == ".png":
                png = raw
            elif shutil.which("sips"):
                subprocess.run(["sips", "-s", "format", "png", str(raw), "--out", str(png)],
                               check=True, capture_output=True)
            else:
                png = None
            record.update(source_url=url, path=str(png) if png else None)
            if png:
                size = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(png)],
                                      capture_output=True, text=True).stdout
                w, h = (int(x) for x in re.findall(r"pixel\w+: (\d+)", size))
                record.update(width=round(w * 0.75, 1), height=round(h * 0.75, 1))  # 96 dpi -> points
        placed.append(record)
    for p in result["problems"]:
        for key in ("text_ru", "author_ru"):
            if p.get(key):
                p[key] = re.sub(r"[ \t]*⟦FIG\d+⟧[ \t]*", " ", p[key]).strip()
                p[key] = re.sub(r" +\n|\n +", "\n", p[key])
    return placed


# Cyrillic letters in text drawings, and the Latin letters a translation may use for them
# (a look-alike first, then a transliteration; В can also be C when a list А, Б, В is translated A, B, C).
LATIN_FOR = {"А": "A", "В": "BVC", "Е": "E", "К": "K", "М": "M", "Н": "HN", "О": "O", "Р": "PR", "С": "CS",
             "Т": "T", "Х": "XH", "Б": "B", "Г": "G", "Д": "D", "Л": "L", "П": "P", "У": "UY", "Ф": "F"}


def latin_labels(text: str, english: str) -> dict[str, str] | None:
    """For a text drawing with Cyrillic labels: the Latin letter for each, taken from the
    letters the English translation actually uses as labels. None if any can't be found."""
    used = set(re.findall(r"(?<![A-Za-z])([A-Z])(?![a-z])", english))
    mapping = {}
    for letter in sorted(set(CYRILLIC.findall(text))):
        choice = next((c for c in LATIN_FOR.get(letter.upper(), "") if c in used and c not in mapping.values()), None)
        if not choice:
            return None
        mapping[letter] = choice
    return mapping


def check(extracted: dict, english: dict[int, str]) -> list[str]:
    """Reasons the set's figures can't be printed with confidence (empty = fine)."""
    problems = []
    crops = extracted.get("figure_crops") or []
    numbers = {p["number"] for p in extracted["problems"]}
    for c in crops:
        if c.get("number") not in numbers:
            problems.append(f"a figure on page {c.get('page', '?')} could not be matched to a problem")
        elif c["kind"] == "text":
            if c["russian"] and latin_labels(c["text"], english.get(c["number"], "")) is None:
                problems.append(f"problem {c['number']}: a drawing has Russian labels {c['russian']} that "
                                "don't match letters in the translation")
        elif not c.get("path"):
            problems.append(f"problem {c['number']}: the image could not be converted for printing")
        elif c["russian"]:
            problems.append(f"problem {c['number']}: the figure contains Russian text {c['russian']}")
    have = {c.get("number") for c in crops}
    for reason in extracted.get("figures") or []:
        m = re.match(r"problem (\d+) refers to a figure", reason)
        if m and int(m.group(1)) not in have:
            problems.append(f"problem {m.group(1)} refers to a figure, but none was found next to it")
    if any("image(s)" in r for r in extracted.get("figures") or []) and not crops:
        problems.append("the source has images, but no figure was found next to any problem")
    return problems


# ── PDF text without the figures ─────────────────────────────────────────────

def _layout(pdf: Path, page: int, x: float, y: float, w: float, h: float) -> list[str]:
    out = subprocess.run(["pdftotext", "-layout", "-f", str(page), "-l", str(page), "-x", str(int(x)),
                          "-y", str(int(y)), "-W", str(max(1, int(w))), "-H", str(max(1, int(h))), str(pdf), "-"],
                         capture_output=True, text=True, check=True).stdout
    return out.replace("\f", "").rstrip("\n").split("\n") if out.strip() else []


def _made_of(token: str, labels: set[str]) -> bool:
    """True if the token is one or more figure labels run together ("20" + "◦" -> "20◦")."""
    if not token:
        return True
    return any(token.startswith(l) and _made_of(token[len(l):], labels) for l in labels if l)


def text_without_figures(pdf: Path, page: int, full_text: str) -> tuple[str, list[str]]:
    """The page's layout text with figure labels taken out, so "20°" or "A Y I B" don't end
    up inside a problem. The whole-page text is kept as it is (its columns are what
    extraction reads):
      - a line of text that runs beside a figure is cut where the text really ends; reading
        that strip of the page on its own shows where that is
      - a line made only of a figure's labels, set right of the text column, is dropped
        (the left margin holds the points, which are never touched)
    Returns (text, warnings)."""
    boxes, words = find_on_page(pdf, page)
    _, width, _ = _words(pdf, page)
    lines = full_text.split("\n")
    warnings = []
    for b in boxes:
        labels = {w["text"] for w in words if w["x0"] >= b["x0"] - 1 and w["x1"] <= b["x1"] + 1
                  and w["y0"] >= b["y0"] - 1 and w["y1"] <= b["y1"] + 1}
        if not labels:
            continue
        beside = [w for w in words if CYRILLIC.search(w["text"]) and w["y1"] > b["y0"] and w["y0"] < b["y1"]
                  and w["x1"] < b["x0"]]
        if beside and b["x0"] >= width / 3:
            y0, y1 = min(w["y0"] for w in beside) - 0.5, max(w["y1"] for w in beside) + 0.5
            # Without the points in front ("6        угольники"): their spacing differs from the page's.
            text_beside = [re.sub(r"^\d{1,2}\s{2,}", "", t.strip())
                           for t in _layout(pdf, page, 0, y0, b["x0"] - 0.5, y1 - y0)]
            text_beside = [t for t in text_beside if len(t) >= 4]
            for i, line in enumerate(lines):
                # The line may start with the points ("6   угольники ..."), so search, don't match the start.
                own = next((t for t in text_beside if t in line and line.rstrip()[-len(t):] != t), None)
                if own is None:
                    continue
                end = line.index(own) + len(own)
                if all(_made_of(r, labels) for r in line[end:].split()):
                    lines[i] = line[:end]
                else:
                    warnings.append(f"page {page}: text beside a figure doesn't separate cleanly from its "
                                    "labels; check the problem text")
        # Labels right of the text column, on a line of their own or after the points ("5    Q").
        kept = []
        for line in lines:
            margin, right = line[:LABEL_INDENT], line[LABEL_INDENT:]
            if right.split() and all(_made_of(t, labels) for t in right.split()) \
                    and all(t.isdigit() for t in margin.split()):
                line = margin.rstrip()
                if not line:
                    continue
            kept.append(line)
        lines = kept
    return "\n".join(lines), sorted(set(warnings))
