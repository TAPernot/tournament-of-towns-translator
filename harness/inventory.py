"""Build the source inventory (manifest.csv) for the whole archive.

Steps:
  1. Read the archive index page and find every link inside a tournament entry.
  2. Classify each link from the surrounding wording (round, variant, classes).
  3. Resolve each source: HTML sections are located on the tournament page
     (some only say "available as PDF/PS" and point to a file), files are downloaded.
  4. Apply recorded human decisions (review.csv), then the classification rules
     for papers the archive doesn't label (see DECISIONS.md).
  5. Write manifest.csv and a reconciliation report, keeping the processing
     status of rows that were already in the manifest.

No model calls happen here, so this step costs nothing.
"""

from __future__ import annotations

import csv
import io
import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from urllib.parse import urldefrag, urljoin

from bs4 import BeautifulSoup
from pypdf import PdfReader

from harness import classify
from harness.fetch import decode_html, fetch, sha256

# The shorter /en/problems/ page only lists recent English tournaments;
# this page lists every tournament from 1980 onwards.
INDEX_URL = "https://www.turgor.ru/en/problems/allproblems.php"
MANIFEST_PATH = Path("manifest.csv")
REVIEW_PATH = Path("review.csv")
REPORT_PATH = Path("logs/inventory_report.md")

DEMO_IDS = [
    "31-fall-basic-junior",
    "31-fall-basic-senior",
    "31-fall-advanced-junior",
    "31-fall-advanced-senior",
]

TOURNAMENT_RE = re.compile(r"Турнир Городов|Tournament of Towns", re.I)
# Columns that later pipeline stages fill in; re-running the inventory keeps them.
PROCESSING_FIELDS = ["status", "output_sha256", "output_problem_count", "model", "cost_usd"]
# Cyrillic letters that look identical to Latin ones (the site has an anchor
# "turnir14vоm" typed with a Cyrillic "о").
LOOKALIKES = str.maketrans("аеорсухАЕОРСХ", "aeopcyxAEOPCX")


@dataclass
class Row:
    id: str
    tournament: int
    years: str
    round: str
    variant: str
    level: str
    date: str
    kind: str              # problem_set | oral_round | solutions | tournament_only
    scope: str             # in_scope | ambiguous | excluded
    source_format: str     # html_text | pdf_ru | tex_ru | pdf_en | ps_ru | other
    language: str
    source_url: str
    source_section: str    # for HTML: position of the section on the page (anchors can be duplicated)
    combined_file: str     # "yes" if one source file holds several rows (e.g. both age groups)
    source_sha256: str
    source_pages: str
    source_problem_count: str  # from the source; rough for HTML, filled at extraction for PDFs
    output_path: str
    output_sha256: str = ""
    output_problem_count: str = ""
    model: str = ""
    cost_usd: str = ""
    status: str = ""
    notes: str = ""
    index_url: str = ""    # the link as it appears in the archive index (key for review.csv)
    index_text: str = ""   # the archive's own wording, for human review
    control_url: str = ""  # an official English edition, used only to check our output (controls.csv)


# ── Reading the index ────────────────────────────────────────────────────────

def _own_text(li) -> str:
    """Text of a <li> without its nested lists."""
    parts = []
    for child in li.children:
        if getattr(child, "name", None) in ("ul", "ol", "li"):
            continue
        parts.append(child.get_text(" ") if hasattr(child, "get_text") else str(child))
    return re.sub(r"\s+", " ", " ".join(parts)).strip()


def _tournament_number(li) -> int | None:
    link = li.find("a", href=True)
    if link and (m := re.match(r"0*(\d+)/index\.php", link["href"])):
        return int(m.group(1))
    if m := re.search(r"(\d+)(?:st|nd|rd|th) Tournament", _own_text(li)):
        return int(m.group(1))
    return None


def _link_kind(href: str, text: str) -> str:
    h, t = href.lower(), text.lower()
    if "oralround" in h or "устный" in t:
        return "oral_round"
    if re.search(r"sol(ution)?s?[-_.\d]", h) or "solution" in t or "решени" in t:
        return "solutions"
    if TOURNAMENT_RE.search(text):
        return "tournament_header"
    return "problem_set"


def read_index() -> tuple[list[dict], list[str]]:
    """Return one dict per link inside a tournament entry, plus ignored links."""
    html = decode_html(fetch(INDEX_URL))
    # Commented-out entries (e.g. unpublished spring rounds) are not live sources.
    html = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    soup = BeautifulSoup(html, "lxml")

    links, ignored = [], []
    for a in soup.find_all("a", href=True):
        lis = [p for p in a.parents if p.name == "li"]  # innermost first
        t_li = next((li for li in lis if TOURNAMENT_RE.search(_own_text(li))), None)
        if t_li is None:
            ignored.append(a["href"])
            continue
        texts = [_own_text(li) for li in lis[: lis.index(t_li)]]
        tournament_text = _own_text(t_li)
        years = re.search(r"(\d{4})\s*-\s*(\d{4})", tournament_text)
        links.append({
            "href": a["href"],
            "url": urljoin(INDEX_URL, a["href"]),
            "text": a.get_text(" ", strip=True),
            "tournament": _tournament_number(t_li),
            "years": years.group(0).replace(" ", "") if years else
                     (re.search(r"\d{4}", tournament_text) or [""])[0],
            "round": next(filter(None, map(classify.round_of, texts)), None),
            "variant": next(filter(None, map(classify.variant_of, texts + [a.get_text()])), None),
            "level": classify.level_of(a.get_text()),
            "date": next(filter(None, map(classify.date_of, texts)), None),
            "kind": _link_kind(a["href"], a.get_text()),
            "context": " | ".join(texts) or tournament_text,
        })
    return links, ignored


# ── Sections on a tournament page ────────────────────────────────────────────

def _strip_tags(html: str) -> str:
    return BeautifulSoup(html, "lxml").get_text()


def page_sections(page_html: str) -> list[dict]:
    """Split a tournament page at its named anchors.

    Back-to-back anchors with nothing between them (one block shared by two
    links, e.g. "<A name=turnir30oom><A name=turnir30oos>") become one section
    with several anchor names.
    """
    marks = list(re.finditer(r"<a\s+name\s*=\s*['\"]?([^'\"\s>]+)['\"]?[^>]*>", page_html, re.I))
    sections, pending = [], []
    for i, mark in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(page_html)
        html = page_html[mark.end(): end]
        pending.append(mark.group(1))
        if not _strip_tags(html).strip(" \r\n\t>-"):
            continue  # empty: this anchor shares the next block
        heading = re.sub(r"\s+", " ", _strip_tags(html)[:400])
        sections.append({
            "anchors": pending, "html": html, "heading": heading,
            "round": classify.round_of(heading), "variant": classify.variant_of(heading),
            "level": classify.level_in_heading(heading), "date": classify.date_of(heading),
        })
        pending = []
    return sections


def find_section(sections: list[dict], anchor: str, link: dict) -> tuple[int | None, str]:
    """Locate the section an index link points to. Returns (position, note).

    Tries, in order: the exact anchor; the anchor with Cyrillic look-alike
    letters normalised; an anchor ending with the requested name; and finally
    the section whose heading matches the round, variant, classes and date
    that the index gives for the link. Any fallback is recorded as a source issue.
    """
    for i, s in enumerate(sections):
        if anchor in s["anchors"]:
            return i, ""
    for i, s in enumerate(sections):
        if anchor.translate(LOOKALIKES) in [a.translate(LOOKALIKES) for a in s["anchors"]]:
            return i, f"source issue: anchor #{anchor} is typed with Cyrillic look-alike letters"
    for i, s in enumerate(sections):
        if any(a.endswith(anchor) for a in s["anchors"]):
            return i, f"source issue: anchor #{anchor} is named differently on the page"

    wanted = {k: link[k] for k in ("round", "variant", "level", "date") if link.get(k)}
    if wanted.get("level"):
        matches = [i for i, s in enumerate(sections) if all(s[k] == v for k, v in wanted.items())]
        if len(matches) == 1:
            i = matches[0]
            return i, (f"source issue: anchor #{anchor} is missing on the page; matched the section "
                       f"headed “{sections[i]['heading'][:80]}”")
    return None, f"anchor #{anchor} not found on page and no unique heading match"


# ── Resolving sources ────────────────────────────────────────────────────────

def count_problems(text: str) -> int | None:
    """Rough count: problem numbers 1, 2, 3... in order.

    Styles seen: "1. ..." at the start of a line (2000s plain text),
    "Задача 1." ("Problem 1.", 1990s HTML) and "Задача 1т." (4th Tournament).
    """
    expected = 1
    pattern = r"^\s{0,10}(\d{1,2})\s*[.)]\s|Задача\s+(\d{1,2})(?!\d)"
    for match in re.finditer(pattern, text, re.M):
        if int(match.group(1) or match.group(2)) == expected:
            expected += 1
    return expected - 1 or None


def describe_pdf(url: str) -> dict:
    data = fetch(url)
    info = {"source_sha256": sha256(data), "source_pages": "", "notes": []}
    try:
        reader = PdfReader(io.BytesIO(data))
        info["source_pages"] = str(len(reader.pages))
        chars = sum(len(page.extract_text() or "") for page in reader.pages)
        if chars < 200:
            info["notes"].append("little or no selectable text: probably scanned, needs OCR")
    except Exception as exc:  # broken or unusual PDFs are recorded, not fatal
        info["notes"].append(f"could not read PDF: {exc}")
    return info


def _empty_source(url: str, fmt: str, note: str) -> dict:
    return {"source_url": url, "source_format": fmt, "language": "ru", "source_section": "",
            "source_sha256": "", "source_pages": "", "source_problem_count": "",
            "heading": {}, "notes": [note]}


# From 37 on, the index links the official English editions. The Russian originals sit at a
# predictable address next to them (checked by hand on the turgor.ru Russian pages, 2026-11-10).
ENGLISH_PDF = re.compile(r"/problems/(\d+)/(fall|spr|spring)-\1-([OA])-eng-auth\.pdf$", re.I)
RU_ROUND = {"fall": "os", "spr": "vs", "spring": "vs"}
RU_VARIANT = {"O": "baz", "A": "sl"}


def russian_original(url: str) -> str | None:
    """The Russian original of an official English problem PDF, or None for any other link."""
    m = ENGLISH_PDF.search(url)
    if not m:
        return None
    n, round_, variant = m.group(1), RU_ROUND[m.group(2).lower()], RU_VARIANT[m.group(3).upper()]
    return f"https://www.turgor.ru/problems/{n}/{round_}-{n}-{variant}-avt.pdf"


def russian_only_rounds(links: list[dict]) -> list[dict]:
    """Rounds published in Russian but not yet in the English index (e.g. 47th spring).
    Checked only for tournaments whose index links English editions, and only for
    rounds the index doesn't list. A missing file is normal (round not held yet)."""
    have = defaultdict(set)
    for link in links:
        m = ENGLISH_PDF.search(link["url"])
        if m:
            have[int(m.group(1))].add("fall" if m.group(2).lower() == "fall" else "spring")
    found = []
    for n, rounds in sorted(have.items()):
        template = next(l for l in links if l["tournament"] == n and ENGLISH_PDF.search(l["url"]))
        for round_ in {"fall", "spring"} - rounds:
            for variant, code in (("basic", "baz"), ("advanced", "sl")):
                url = f"https://www.turgor.ru/problems/{n}/{'os' if round_ == 'fall' else 'vs'}-{n}-{code}-avt.pdf"
                try:
                    fetch(url)
                except Exception:
                    continue
                found.append({**template, "href": url, "url": url, "text": url.rsplit("/", 1)[1],
                              "round": round_, "variant": variant, "level": None, "date": None,
                              "kind": "problem_set",
                              "context": f"not in the English index; Russian original found at {url}"})
    return found


def resolve(link: dict) -> dict:
    """Find what a link actually points to: an HTML section or a file."""
    url, fragment = urldefrag(link["url"])
    if url.lower().endswith(".pdf"):
        russian = russian_original(url)
        if russian:
            try:
                info = describe_pdf(russian)
            except Exception as exc:  # no Russian original: keep the English edition, flagged
                info = None
                note = f"Russian original {russian} not found ({exc}); only the English edition is linked"
            if info:
                info["notes"].append(f"Russian original used; the linked English edition {url} is a control")
                return {**info, "source_url": russian, "source_format": "pdf_ru", "language": "ru",
                        "source_section": "", "source_problem_count": "", "heading": {}, "control_url": url}
        info = describe_pdf(url)
        if russian:
            info["notes"].append(note)
        is_english = "eng" in url.lower()
        return {**info, "source_url": url, "source_format": "pdf_en" if is_english else "pdf_ru",
                "language": "en" if is_english else "ru", "source_section": "",
                "source_problem_count": "", "heading": {}}

    if not fragment:
        return _empty_source(url, "other", "link to a tournament page with no section anchor")

    sections = page_sections(decode_html(fetch(url)))
    position, note = find_section(sections, fragment, link)
    if position is None:
        return _empty_source(link["url"], "html_text", note)
    section = sections[position]
    notes = [note] if note else []
    text = _strip_tags(section["html"])

    file_link = re.search(r"href\s*=\s*['\"]?([^'\"\s>]+\.(pdf|ps|doc))", section["html"], re.I)
    if file_link and len(text.strip()) < 600:
        # The section is only a header plus "available as PDF / PS / DOC".
        file_url = urljoin(url, file_link.group(1))
        extension = file_link.group(2).lower()
        tex_url = re.sub(r"\.ps$", ".tex", file_url, flags=re.I)
        tex = None
        if extension == "ps":
            try:  # the TeX source, published next to the PostScript, can be compiled (tex_source.py)
                tex = fetch(tex_url)
            except Exception:
                tex = None
        if tex:
            info = {"source_sha256": sha256(tex), "source_pages": "",
                    "notes": [f"TeX source used (compiled to PDF in code); the linked {file_url} has no usable text"]}
            file_url, extension = tex_url, "tex"
        elif extension == "pdf":
            info = describe_pdf(file_url)
        else:
            info = {"source_sha256": sha256(fetch(file_url)), "source_pages": "",
                    "notes": [f".{extension} file: convert to PDF/text before extraction"]}
        info["notes"] = notes + info["notes"] + [f"HTML section #{fragment} only links to this file"]
        return {**info, "source_url": file_url, "source_format": f"{extension}_ru", "language": "ru",
                "source_section": "", "source_problem_count": "", "heading": section}

    count = count_problems(text)
    if not count:
        notes.append("could not count problems automatically")
    return {"source_url": link["url"], "source_format": "html_text", "language": "ru",
            "source_section": str(position), "source_sha256": sha256(text.encode()),
            "source_pages": "", "source_problem_count": str(count or ""),
            "heading": section, "notes": notes}


# ── Building rows ────────────────────────────────────────────────────────────

def load_review() -> dict[str, dict]:
    """Human decisions, keyed by the index link. See review.csv for the reasons."""
    if not REVIEW_PATH.exists():
        return {}
    with REVIEW_PATH.open(encoding="utf-8") as f:
        return {r["index_url"]: r for r in csv.DictReader(f) if r["index_url"].strip()}


def _excluded_row(link: dict, kind: str, n: int) -> Row:
    t = link["tournament"] or 0
    return Row(
        id=f"{t:02d}-{kind}-{n}", tournament=t, years=link["years"], round=link["round"] or "",
        variant=link["variant"] or "", level="", date=link["date"] or "", kind=kind,
        scope="excluded", source_format="pdf_en" if link["url"].endswith(".pdf") else "other",
        language="", source_url=link["url"], source_section="", combined_file="",
        source_sha256="", source_pages="", source_problem_count="", output_path="",
        notes="out of scope: not a written problem set", index_url=link["url"], index_text=link["text"],
    )


def build_rows(links: list[dict]) -> list[Row]:
    rows: list[Row] = []
    tournaments_with_sets = {l["tournament"] for l in links if l["kind"] == "problem_set"}
    excluded_counter: Counter = Counter()

    # 1. One row per link (two rows when one link covers both age groups).
    for link in links:
        kind = link["kind"]
        if kind == "tournament_header":
            if link["tournament"] in tournaments_with_sets:
                continue  # the header just links to the page; its sections are listed separately
            kind = "tournament_only"
        if kind in ("oral_round", "solutions"):
            excluded_counter[(link["tournament"], kind)] += 1
            rows.append(_excluded_row(link, kind, excluded_counter[(link["tournament"], kind)]))
            continue

        try:
            source = resolve(link)
        except Exception as exc:
            source = _empty_source(link["url"], "other", f"fetch failed: {exc}")

        # The index wording comes first; the page heading fills any gaps.
        heading = source["heading"]
        round_ = link["round"] or heading.get("round")
        variant = link["variant"] or heading.get("variant")
        date = link["date"] or heading.get("date")
        levels = [link["level"] or heading.get("level")]
        if levels == [None] and kind == "problem_set":
            levels = ["junior", "senior"]  # one source for both age groups
        for level in levels:
            rows.append(Row(
                id="", tournament=link["tournament"] or 0, years=link["years"], round=round_ or "",
                variant=variant or "", level=level or "", date=date or "", kind=kind, scope="",
                source_format=source["source_format"], language=source["language"],
                source_url=source["source_url"], source_section=source["source_section"],
                combined_file="", source_sha256=source["source_sha256"],
                source_pages=source["source_pages"], source_problem_count=source["source_problem_count"],
                output_path="", notes="; ".join(source["notes"]), index_url=link["url"],
                index_text=link["context"], control_url=source.get("control_url", ""),
            ))

    # 2. Recorded human decisions (review.csv).
    review = load_review()
    for r in rows:
        decision = review.get(r.index_url)
        if not decision:
            continue
        for field in ("round", "variant", "level", "scope"):
            if decision.get(field):
                setattr(r, field, decision[field])
        r.notes = "; ".join(filter(None, [r.notes, f"review: {decision['reason']}"]))

    # 3. Rules for papers the archive doesn't label (DECISIONS.md, "Unlabelled papers").
    papers = [r for r in rows if r.kind == "problem_set" and r.scope != "excluded"]
    tournaments_with_rounds = {r.tournament for r in papers if r.round}
    for r in papers:
        if not r.round and r.tournament not in tournaments_with_rounds:
            r.round = "single"
            r.notes = "; ".join(filter(None, [r.notes, "rule: the tournament had a single round"]))
    # Decide from the labels the archive (or review) gave, before any rule changes them.
    labelled = defaultdict(set)
    for r in papers:
        if r.variant:
            labelled[(r.tournament, r.round)].add(r.variant)
    for r in papers:
        if r.variant or not r.round:
            continue
        labels = labelled[(r.tournament, r.round)]
        if "advanced" in labels:
            continue  # a labelled advanced paper already exists: leave this one for a human
        reason = "unlabelled paper alongside a basic one" if labels else "only paper in the round"
        r.variant = "advanced"
        r.notes = "; ".join(filter(None, [r.notes, f"rule: main paper classified as advanced ({reason})"]))

    # 4. Scope, ids and output paths.
    for r in rows:
        if r.scope == "excluded" and r.id:
            continue
        missing = [n for n in ("round", "variant", "level") if not getattr(r, n)]
        if missing:
            r.notes = "; ".join(filter(None, [r.notes, "could not determine " + ", ".join(missing)]))
        if not r.scope:
            problem = missing or r.kind != "problem_set" or "not found" in r.notes or "fetch failed" in r.notes
            r.scope = "ambiguous" if problem else "in_scope"
        r.id = f"{r.tournament:02d}-{r.round or 'unknown'}-{r.variant or 'unknown'}-{r.level or 'unknown'}"
        if r.scope == "excluded" and r.kind == "problem_set":
            r.id += "-excluded"
        r.output_path = f"output/{r.level}/{r.variant}/{r.id}.pdf" if r.scope == "in_scope" else ""

    # One file feeding several rows must be split at extraction time.
    by_url = Counter(r.source_url for r in rows if r.kind == "problem_set")
    for r in rows:
        if r.kind == "problem_set" and r.source_format != "html_text" and by_url[r.source_url] > 1:
            r.combined_file = "yes"

    # Two sources claiming the same slot is a duplicate to review, not something to guess at.
    by_id = defaultdict(list)
    for r in rows:
        by_id[r.id].append(r)
    for row_id, group in by_id.items():
        if len(group) > 1:
            for i, r in enumerate(group):
                r.id = f"{row_id}-dup{i + 1}"
                r.scope, r.output_path = "ambiguous", ""
                r.notes = "; ".join(filter(None, [r.notes, f"duplicate: {len(group)} sources for {row_id}"]))
    return rows


# ── Writing outputs ──────────────────────────────────────────────────────────

def merge_existing(rows: list[Row]) -> None:
    """Keep processing results from a previous manifest; set defaults for new rows."""
    previous = {}
    if MANIFEST_PATH.exists():
        with MANIFEST_PATH.open(encoding="utf-8") as f:
            previous = {r["id"]: r for r in csv.DictReader(f)}
    for r in rows:
        old = previous.get(r.id)
        same_source = old and old.get("source_sha256") == r.source_sha256
        if same_source:
            for name in PROCESSING_FIELDS:
                setattr(r, name, old.get(name, ""))
            if not r.source_problem_count and old.get("source_problem_count"):
                r.source_problem_count = old["source_problem_count"]  # counted at extraction
            if old.get("output_path") and r.scope == "in_scope":
                r.output_path = old["output_path"]  # render may have written elsewhere (--output-root)
        elif old and old.get("status") == "done":
            r.status = "source_changed"  # the source was edited since we processed it
        # A needs_review set by a run (in scope before and now) stays; one that came from
        # the inventory itself is worked out again, since a review decision may have settled it.
        kept_review = same_source and r.status == "needs_review" and r.scope == old.get("scope") == "in_scope"
        if not kept_review and (not r.status or r.status in ("not_run", "needs_review", "excluded")):
            r.status = {"in_scope": "not_run", "ambiguous": "needs_review"}.get(r.scope, "excluded")


def write_manifest(rows: list[Row]) -> None:
    rows.sort(key=lambda r: (r.tournament, r.round, r.variant, r.level, r.id))
    with MANIFEST_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[fld.name for fld in fields(Row)])
        writer.writeheader()
        writer.writerows(asdict(r) for r in rows)


def write_report(links: list[dict], ignored: list[str], rows: list[Row]) -> list[str]:
    """Reconcile the index against the manifest and return any problems found."""
    problems = []
    lines = ["# Inventory reconciliation", "", f"Index: {INDEX_URL}", ""]

    lines += ["## Links", "",
              f"- Links inside tournament entries: {len(links)}",
              f"- Links outside tournament entries (navigation etc., ignored): {len(ignored)}"]
    for kind, n in sorted(Counter(l["kind"] for l in links).items()):
        lines.append(f"  - {kind}: {n}")

    # Every index link must end up in the manifest.
    recorded = {r.index_url for r in rows}
    unmapped = [l for l in links if l["kind"] != "tournament_header" and l["url"] not in recorded]
    lines += ["", f"- Index links not accounted for in the manifest: {len(unmapped)}"]
    lines += [f"  - {l['url']}" for l in unmapped]
    if unmapped:
        problems.append(f"{len(unmapped)} index links missing from the manifest")

    lines += ["", "## Manifest rows", ""]
    for key in ("scope", "source_format", "status"):
        counts = Counter(getattr(r, key) for r in rows)
        lines.append(f"- By {key}: " + ", ".join(f"{k or '—'} {v}" for k, v in sorted(counts.items())))

    lines += ["", "## How rows were classified", ""]
    for label, marker in (("Index wording and page headings only", None),
                          ("Rule: single round", "rule: the tournament had a single round"),
                          ("Rule: unlabelled main paper → advanced", "rule: main paper"),
                          ("Recorded human decision (review.csv)", "review:"),
                          ("Source issue worked around", "source issue")):
        if marker is None:
            n = sum(1 for r in rows if r.kind == "problem_set" and not re.search(r"rule:|review:", r.notes))
        else:
            n = sum(1 for r in rows if marker in r.notes)
        lines.append(f"- {label}: {n}")

    lines += ["", "## Source issues found on the website", ""]
    for r in rows:
        for note in r.notes.split("; "):
            if note.startswith("source issue"):
                lines.append(f"- `{r.id}`: {note}")

    # A complete modern tournament has 2 rounds x 2 variants x 2 age groups = 8 problem sets.
    lines += ["", "## Tournaments without the usual 8 in-scope problem sets", "",
              "| Tournament | Years | In scope | Ambiguous | Excluded sets |", "|---|---|---|---|---|"]
    per_t = defaultdict(list)
    for r in rows:
        if r.kind not in ("oral_round", "solutions"):
            per_t[r.tournament].append(r)
    for t in sorted(per_t):
        group = per_t[t]
        counts = Counter(r.scope for r in group)
        if counts["in_scope"] != 8:
            lines.append(f"| {t} | {group[0].years} | {counts['in_scope']} | {counts['ambiguous']} | "
                         f"{counts['excluded']} |")

    lines += ["", "## Ambiguous rows (need a human decision)", ""]
    ambiguous = [r for r in rows if r.scope == "ambiguous"]
    lines += [f"- `{r.id}`: {r.notes} — index text: “{r.index_text[:120]}”" for r in ambiguous] or ["- none"]

    lines += ["", "## Demonstration sets", ""]
    by_id = {r.id: r for r in rows}
    for demo in DEMO_IDS:
        r = by_id.get(demo)
        if r is None or r.scope != "in_scope":
            problems.append(f"demo set {demo} missing or not in scope")
            lines.append(f"- `{demo}`: **MISSING OR NOT IN SCOPE**")
        else:
            lines.append(f"- `{demo}`: {r.source_format}, {r.source_url}, date {r.date}, "
                         f"problems {r.source_problem_count or 'counted at extraction'}")

    lines += ["", "## Result", ""]
    lines += [f"- PROBLEM: {p}" for p in problems] or ["- OK: every index link is accounted for and all demo sets are in scope."]

    REPORT_PATH.parent.mkdir(exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return problems


CONTROL_NOTE = ("Disclosed control for QA only; not our translation. Official English edition linked "
                "from the archive index; the Russian original is the source.")


def update_controls(rows: list[Row]) -> int:
    """Add a controls.csv row for each set whose index link was an English edition.
    Rows already there (written or checked by hand) are left alone."""
    from harness.controls import CONTROLS_PATH
    with CONTROLS_PATH.open(encoding="utf-8") as f:
        reader = csv.DictReader(f)
        columns, existing = reader.fieldnames, list(reader)
    have = {r["set_id"] for r in existing}
    added = [{"set_id": r.id, "control_url": r.control_url, "publisher": "turgor.ru (official English edition)",
              "stated_points": "", "notes": CONTROL_NOTE, "source_points_checked": ""}
             for r in rows if r.control_url and r.scope == "in_scope" and r.id not in have]
    if added:
        with CONTROLS_PATH.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=columns)
            writer.writeheader()
            writer.writerows(existing + added)
    return len(added)


def run() -> int:
    links, ignored = read_index()
    print(f"Index: {len(links)} links in tournament entries")
    extra = russian_only_rounds(links)
    if extra:
        print(f"Found {len(extra)} Russian paper(s) not in the English index: "
              + ", ".join(l["text"] for l in extra))
    links += extra
    rows = build_rows(links)
    merge_existing(rows)
    write_manifest(rows)
    added = update_controls(rows)
    if added:
        print(f"Controls: {added} official English edition(s) added to controls.csv")
    problems = write_report(links, ignored, rows)
    counts = Counter(r.scope for r in rows)
    print(f"Manifest: {len(rows)} rows ({dict(counts)}) -> {MANIFEST_PATH}")
    print(f"Report: {REPORT_PATH}")
    for p in problems:
        print(f"PROBLEM: {p}")
    return 1 if problems else 0
