"""Turn a checked translation into the English PDF, then check the PDF itself.

Input:  work/<set_id>/extracted.json   (numbers, points, authors, scoring rule: from code)
        work/<set_id>/translation.json (chosen model translation, from `run.py translate`)
Output: output/<level>/<variant>/<set_id>.pdf, plus work/<set_id>/render/ (the .tex,
        the compile log, page images and qa.json), and the manifest row is updated.

Everything on the page except the problem text, author names and footnote comes
from code. The model's LaTeX is only allowed through a short list of maths
commands, because a LaTeX file can read files and run commands.
"""

from __future__ import annotations

import csv
import getpass
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import unicodedata
from datetime import date
from pathlib import Path

from pypdf import PdfReader

from harness import controls, llm
from harness import figures
from harness import translate as translate_mod
from harness.inventory import MANIFEST_PATH
from harness.pipeline import WORK_DIR, manifest_row

CREATOR = "tot-archive-agent"
# Fixed timestamp (the date this renderer was written), so the same input always gives
# a byte-identical PDF and an unchanged hash in the manifest means nothing changed.
RENDER_EPOCH = "1794182400"  # 2026-11-09 00:00 UTC

# The scoring rule printed under the heading is a fixed phrase, so it's translated
# here rather than by the model. An unknown phrase stops the render for review.
SCORING_NOTES = {
    "Итог подводится по трем задачам, по которым достигнуты наилучшие результаты":
        "The final score is based on the three problems with the best results.",
    "Итог подводится по трем задачам, по которым достигнуты наилучшие результаты, "
    "баллы за пункты одной задачи суммируются":
        "The final score is based on the three problems with the best results; "
        "points for parts of the same problem are added together.",
}


def scoring_key(note: str) -> str:
    """ё/е and the closing full stop vary between sheets; the wording does not."""
    # "очки" and "баллы" both mean points (20th Tournament uses очки); ";" and "," vary.
    note = unicodedata.normalize("NFC", note).replace("ё", "е").replace(";", ",").replace("очки", "баллы")
    return re.sub(r"\s+", " ", note).strip().rstrip(".").strip()


PART_LETTERS = str.maketrans("абвгде", "abcdef")
POINTS_LABEL = re.compile(r"(?m)^\s*(\d{1,2})\.\s*\[(\d+) points?(?::[^\]]*)?\]")
# Sheets that give no points at all (early tournaments): find problems by their number.
NUMBER_LABEL = re.compile(r"(?m)^\s*(\d{1,2})\.\s+()")

ROUND_NAMES = {"fall": "Autumn Round", "spring": "Spring Round", "round1": "Round 1", "round2": "Round 2", "single": ""}
VARIANT_NAMES = {"basic": "Basic Paper (O-level)", "advanced": "Advanced Paper (A-level)"}
LEVEL_NAMES = {"junior": "Junior", "senior": "Senior"}

ALLOWED_MATH = {
    "parallel", "ne", "neq", "le", "leq", "ge", "geq", "cdot", "cdots", "ldots", "dots", "times", "div",
    "frac", "sqrt", "pm", "mp", "angle", "triangle", "circ", "perp", "equiv", "pmod", "bmod", "mid",
    "infty", "in", "notin", "subset", "cup", "cap", "sum", "prod", "lfloor", "rfloor", "lceil", "rceil",
    "overline", "text", "mathrm", "quad", "left", "right", "to", "rightarrow", "Rightarrow", "approx",
    "alpha", "beta", "gamma", "delta", "varepsilon", "epsilon", "pi", "varphi", "phi", "lambda", "mu",
    "sigma", "omega", "Delta", "ell", "underbrace", "overbrace", "binom", "dfrac", "tfrac", "mathbb",
    "vdots", "ddots", "operatorname", "max", "min", "gcd", "log", "sin", "cos", "tan", "neg", "land", "lor",
    "{", "}", ",", ";", "!", " ", "|", "overrightarrow", "vec", "begin", "end", "\\",
    # the rest of the Greek alphabet (6th spring uses \Gamma for a curve)
    "zeta", "eta", "theta", "vartheta", "iota", "kappa", "nu", "xi", "rho", "varrho", "tau", "upsilon",
    "chi", "psi", "varsigma", "Gamma", "Theta", "Lambda", "Xi", "Pi", "Sigma", "Upsilon", "Phi", "Psi", "Omega",
}
# \begin/\end only for these (a table of numbers, a matrix, a case split); \\ is their row break.
ALLOWED_ENVIRONMENTS = {"array", "matrix", "pmatrix", "bmatrix", "vmatrix", "cases"}
LATEX_SPECIALS = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "#": r"\#", "_": r"\_",
                  "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
MATH_SPAN = re.compile(r"(\$[^$]*\$)")
MATH_COMMAND = re.compile(r"\\([A-Za-z]+|.)")


class RenderError(RuntimeError):
    pass


def ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def escape(text: str) -> str:
    return "".join(LATEX_SPECIALS.get(ch, ch) for ch in text)


# "7^7^7^7" with no braces is not valid LaTeX ("Double superscript"). It only appears when a
# problem itself writes powers with a caret as notation (30th Tournament: "a^b обозначает
# число a в степени b", and the problem is about where to put the brackets), so the carets
# are printed literally, exactly as the source shows them.
CARET_CHAIN = re.compile(r"[A-Za-z0-9]+(?:\^[A-Za-z0-9]+){2,}")


def _literal_carets(math: str) -> str:
    return CARET_CHAIN.sub(lambda m: m.group(0).replace("^", r"\text{\textasciicircum}"), math)


TEXT_ELLIPSIS = re.compile(r"\\l?dots\b")


def to_latex(text: str) -> str:
    """Escape plain text; let maths through only if it uses allowed commands."""
    parts = []
    for part in MATH_SPAN.split(text.strip()):
        if part.startswith("$") and part.endswith("$") and len(part) > 1:
            bad = sorted({c for c in MATH_COMMAND.findall(part) if c not in ALLOWED_MATH}
                         | {f"{{{e}}}" for e in re.findall(r"\\(?:begin|end)\{([^}]*)\}", part)
                            if e not in ALLOWED_ENVIRONMENTS})
            if bad or "^^" in part:
                raise RenderError(f"maths uses commands not on the allowed list: {bad or ['^^']} in {part!r}")
            parts.append(_literal_carets(part))
        else:
            # "\dots" written in plain text (30th autumn: "1, 2, 1, 2, 3, \dots)") means an
            # ellipsis and nothing else; any other command in plain text is still escaped.
            # A literal "\n" in plain text (the model escaped its line break twice, 6th spring)
            # is a line break; "\n" before a letter could be a command, so it is left alone.
            part = re.sub(r"\\n(?![A-Za-z])", "\n", part)
            parts.append(r"\ldots{}".join(escape(piece) for piece in TEXT_ELLIPSIS.split(part)))
    # Blank line = new paragraph; single line break (e.g. before "2)") = forced line break.
    paragraphs = re.split(r"\n\s*\n", "".join(parts))
    return "\n\n".join(re.sub(r"\s*\n\s*", r" \\\\" + "\n", para) for para in paragraphs)


def _year_only(header_ru: str) -> str:
    m = re.search(r"\b(19\d\d|20\d\d)\s*г", header_ru)
    return m.group(1) if m else ""


def heading(row: dict, extracted: dict) -> dict:
    classes = (extracted.get("classes") or "").replace("-", "–").replace(" ", "")
    level = LEVEL_NAMES[row["level"]] + (f": Grades {classes}" if classes else "")
    when_text = extracted.get("date") or row.get("date")  # the sheet's own date wins (pipeline.extract)
    when = date.fromisoformat(when_text) if when_text else None
    return {
        "series": f"{ordinal(int(row['tournament']))} Tournament, {row['years'].replace('-', '–')}",
        "round": ROUND_NAMES.get(row["round"], row["round"]),
        "paper": f"{VARIANT_NAMES[row['variant']]}, {level}",
        # Some older sheets give only the year ("Осенний тур 1990 г."): print the year then.
        "date": f"{when.day} {when:%B %Y}" if when else _year_only(extracted.get("header_ru") or ""),
    }


def pdf_title(row: dict, head: dict) -> str:
    return " - ".join(x for x in ["Tournament of Towns", head["series"].split(",")[0] + " " + row["years"], head["round"],
                                  head["paper"], head["date"]] if x)


MAX_FIGURE_WIDTH = 400  # points; the text block is about 470


def _figure_tex(figure: dict) -> str:
    """One figure, centred under the problem text. Copied crops keep their original size."""
    if figure["kind"] == "text":  # a drawing made of characters: printed exactly, in a fixed-width font
        # Centred as a block; a fixed-width character is 0.525em wide in Computer Modern Typewriter.
        width = round(0.53 * max(len(line) for line in figure["text"].split("\n")) + 0.5, 1)
        return ("\n\\par{\\footnotesize\\centering\\begin{minipage}{" + f"{width}em" + "}\n\\begin{verbatim}\n"
                + figure["text"] + "\n\\end{verbatim}\n\\end{minipage}\\par}\n")
    width = min(figure["width"], MAX_FIGURE_WIDTH)
    return (f"\n\\par\\smallskip{{\\centering\\includegraphics[width={width}pt]{{{figure['file']}}}\\par}}"
            "\\smallskip\n")


def build_tex(row: dict, extracted: dict, chosen: dict, figure_list: list[dict] | None = None) -> str:
    head = heading(row, extracted)
    note_ru = extracted.get("scoring_note_ru")
    if note_ru and scoring_key(note_ru) not in SCORING_NOTES:
        raise RenderError(f"unknown scoring rule, add its translation to SCORING_NOTES: {note_ru!r}")
    scoring_en = SCORING_NOTES[scoring_key(note_ru)] if note_ru else ""
    translated = {p["number"]: p for p in chosen["translation"]["problems"]}

    body = []
    for p in extracted["problems"]:
        t = translated.get(p["number"])
        if not t:
            raise RenderError(f"problem {p['number']} has no translation")
        points = f"[{p['points']} point{'s' if p['points'] != 1 else ''}" if p.get("points") else ""
        if points and p.get("part_points"):  # e.g. [9 points: (a) 2, (b) 7]
            points += ": " + ", ".join(f"({k.translate(PART_LETTERS)}) {v}" for k, v in p["part_points"].items())
        points += "]" if points else ""
        author = (t.get("author_en") or "").strip()
        # Figures copied from the source (figures.py), under the problem they belong to.
        drawn = "".join(_figure_tex(f) for f in figure_list or [] if f.get("number") == p["number"])
        body.append(
            f"\\problem{{{p['number']}}}{{{points}}}\n{to_latex(t['text_en'])}" + drawn
            + (f"\n\\author{{{escape(author)}}}" if author else "") + "\n"
        )
    notes = (chosen["translation"].get("notes_en") or "").strip() if extracted.get("notes_ru") else ""
    notes = re.sub(r"^(Note|Remark)\s*[:.]\s*", "", notes)  # the label is printed by code

    title = pdf_title(row, head)
    url = row["source_url"]
    url_tex = url.replace("#", "\\#")
    model = f"{chosen['model']}, prompt {chosen['prompt_version']}"
    backups = sorted(set((chosen.get("problem_models") or {}).values()))
    if backups:
        numbers = ", ".join(sorted(chosen["problem_models"], key=int))
        model += f"; problem(s) {numbers} by {', '.join(backups)}"
    round_sep = " --- " if head["round"] and head["date"] else ""
    # A single-round paper may have neither a round name nor a date: then no line at all
    # (an empty line ending in \\ is a LaTeX error).
    when_line = escape(head["round"]) + round_sep + escape(head["date"])
    round_line = when_line + "\\\\[3pt]" if when_line else ""
    scoring = (f"\\begin{{center}}\\itshape {escape(scoring_en)}\\end{{center}}" if note_ru else "")
    note_block = f"\\par\\bigskip\\textbf{{Note in the original.}} {to_latex(notes)}" if notes else ""
    problems_tex = "".join(body)
    diagram_note = " Diagrams are copied from the Russian original." if figure_list else ""
    rulings = chosen.get("rulings") or []
    if rulings:  # the tie-break model settled a disagreement (arbiter.py): said, never silent
        numbers = ", ".join(str(r["number"]) for r in rulings)
        diagram_note = (f" Where the translator and the meaning check disagreed (problem {numbers}), a third model"
                        f" ({escape(rulings[0]['by'])}) decided.") + diagram_note
    graphics = "\\usepackage{graphicx}\n" if any(f["kind"] != "text" for f in figure_list or []) else ""
    return rf"""\documentclass[11pt]{{article}}
\usepackage[a4paper,margin=2.2cm,bottom=3.2cm,footskip=1.6cm]{{geometry}}
\usepackage{{fancyhdr}}
\usepackage{{amsmath,amssymb}}
\usepackage{{hyperref}}
{graphics}\hypersetup{{pdftitle={{{escape(title)}}}, pdfsubject={{Unofficial English translation of {escape(url)}}},
  pdfauthor={{}}, pdfcreator={{{CREATOR}}}, pdfkeywords={{}}, colorlinks=true, urlcolor=black}}
% The disclosure sits at the foot of every page, so it can't spill onto a page of its own.
\pagestyle{{fancy}}
\fancyhf{{}}
\renewcommand{{\headrulewidth}}{{0pt}}
\renewcommand{{\footrulewidth}}{{0.4pt}}
\fancyfoot[L]{{\parbox[t]{{0.86\textwidth}}{{\scriptsize Unofficial English translation of the Russian original,
  \url{{{url_tex}}}. Problem text, authors and notes translated by a language model ({escape(model)}) and checked
  automatically; numbers, points, dates and the scoring rule are taken from the source by code. Solutions are not included.{diagram_note}}}}}
\fancyfoot[R]{{\small\thepage}}
\setlength{{\parindent}}{{0pt}}
\setlength{{\parskip}}{{4pt}}
\newcommand{{\problem}}[2]{{\par\bigskip\textbf{{#1.}}\ \textit{{#2}}\ }}
\renewcommand{{\author}}[1]{{\par\hfill\textit{{#1}}}}
\begin{{document}}
\begin{{center}}
{{\Large\bfseries Tournament of Towns}}\\[3pt]
{escape(head['series'])}\\
{round_line}
{{\large\bfseries {escape(head['paper'])}}}
\end{{center}}
{scoring}
{problems_tex}
{note_block}
\end{{document}}
"""


def compile_pdf(tex: str, render_dir: Path, name: str) -> tuple[Path, str]:
    if not shutil.which("tectonic"):
        raise RenderError("tectonic is not installed (brew install tectonic)")
    render_dir.mkdir(parents=True, exist_ok=True)
    tex_path = render_dir / f"{name}.tex"
    tex_path.write_text(tex, encoding="utf-8")
    env = {**os.environ, "SOURCE_DATE_EPOCH": RENDER_EPOCH}
    proc = subprocess.run(
        ["tectonic", "--untrusted", "--keep-logs", "--chatter", "minimal", "--outdir", ".", tex_path.name],
        cwd=render_dir, env=env, capture_output=True, text=True, timeout=300,
    )
    log_path = render_dir / f"{name}.log"
    log = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
    if proc.returncode != 0:
        raise RenderError(f"LaTeX failed: {(proc.stderr or proc.stdout)[-800:]}")
    return render_dir / f"{name}.pdf", log


def _squash(text: str) -> str:
    return re.sub(r"\s+", "", text)


def check_pdf(pdf_path: Path, row: dict, extracted: dict, chosen: dict, log: str) -> tuple[list[str], dict]:
    """Read the PDF back and compare it with what should be on it. Returns problems found."""
    problems = []
    reader = PdfReader(str(pdf_path))
    # NFKC turns ligatures back into letters ("ﬃ" in "Unofficial" -> "ffi").
    text = unicodedata.normalize("NFKC", "\n".join(page.extract_text() or "" for page in reader.pages))
    sheet = text.split("Unofficial English translation")[0]  # everything above the disclosure footer
    meta = reader.metadata or {}
    raw = pdf_path.read_bytes()

    # 1. The compile log: missing glyphs mean characters silently vanished.
    if "Missing character" in log:
        problems.append("missing characters in the font: " + "; ".join(
            sorted(set(re.findall(r"Missing character: There is no (.+?) in font", log)))))
    overfull = re.findall(r"Overfull \\hbox \(([\d.]+)pt too wide\)", log)
    if any(float(x) > 2 for x in overfull):
        problems.append(f"text sticks into the margin: overfull lines {overfull}")

    # 2. Problem numbers and points, in order.
    no_points = not any(p.get("points") for p in extracted["problems"])
    label = NUMBER_LABEL if no_points else POINTS_LABEL
    found = [(int(n), int(pts) if pts else None) for n, pts in label.findall(text)]
    want = [(p["number"], p["points"]) for p in extracted["problems"]]
    if found != want:
        problems.append(f"problem numbers/points on the page {found} differ from the source {want}")

    # 3. Every source number, every author, the footnote, the scoring rule, the disclosure.
    flat = _squash(text)
    blocks = label.split(text)[3::3]  # split keeps the two groups; take the text after each label
    translated = {p["number"]: p for p in chosen["translation"]["problems"]}
    for p, block in zip(extracted["problems"], blocks):
        lost = [n for n in re.findall(r"\d+", p["text_ru"]) if n not in _squash(block)]
        if lost:
            problems.append(f"problem {p['number']}: numbers not on the page: {lost}")
        author = translated[p["number"]].get("author_en") or ""
        if author and _squash(author) not in flat:
            problems.append(f"problem {p['number']}: author '{author}' not on the page")
    if extracted.get("notes_ru") and "Note in the original" not in text:
        problems.append("the source footnote is missing")
    if extracted.get("scoring_note_ru") and _squash(SCORING_NOTES[scoring_key(extracted["scoring_note_ru"])]) not in flat:
        problems.append("the scoring rule is missing")
    page_texts = [unicodedata.normalize("NFKC", page.extract_text() or "") for page in reader.pages]
    for i, page_text in enumerate(page_texts, start=1):
        if "Unofficial English translation" not in page_text:
            problems.append(f"page {i}: the disclosure footer is missing")
        if len(_squash(page_text.split("Unofficial English translation")[0])) < 80:
            problems.append(f"page {i} holds no problem text (only the footer)")

    # 4. Nothing that shouldn't be there.
    if re.search(r"[А-Яа-яЁё]", text):
        problems.append("Russian letters on the page")
    if re.search(r"\\[A-Za-z]+|\$|\^\{|_\{", text):
        problems.append("raw LaTeX on the page (a formula did not render)")
    added = (len(translate_mod.SOLUTION_WORDS.findall(sheet))
             - sum(len(translate_mod.SOURCE_SOLUTION_WORDS.findall(p["text_ru"])) for p in extracted["problems"]))
    if added > 0:
        problems.append("the page mentions a solution, hint or answer that the source does not")
    secrets = [s for s in ("sk-or-", "/Users/", getpass.getuser(), "OPENROUTER") if s]
    leaks = [s for s in secrets if s.encode() in raw or s in text or any(s in str(v) for v in meta.values())]
    if leaks:
        problems.append(f"private text found in the PDF: {leaks}")

    # 5. Metadata.
    if meta.get("/Author"):
        problems.append(f"PDF author should be empty, is {meta.get('/Author')!r}")
    if "Unofficial English translation" not in str(meta.get("/Subject", "")):
        problems.append("PDF subject lacks the disclosure")
    if meta.get("/Creator") != CREATOR:
        problems.append(f"PDF creator is {meta.get('/Creator')!r}")

    facts = {"pages": len(reader.pages), "problems_on_page": len(found), "title": str(meta.get("/Title")),
             "subject": str(meta.get("/Subject")), "overfull_lines_pt": overfull}
    return problems, facts


def page_images(pdf_path: Path, render_dir: Path) -> list[str]:
    """PNG per page for inspection (needs poppler's pdftoppm; skipped if missing)."""
    if not shutil.which("pdftoppm"):
        return []
    for old in render_dir.glob("page-*.png"):
        old.unlink()
    subprocess.run(["pdftoppm", "-png", "-r", "110", str(pdf_path), str(render_dir / "page")], check=True)
    return sorted(str(p) for p in render_dir.glob("page-*.png"))


def _translation_cost(set_id: str, chosen: dict) -> float:
    """What the model calls behind this translation cost: the paid translation and
    meaning-check calls for each attempt's exact request, even if this run was answered
    from cache."""
    paid = {e["request_hash"]: e["cost_usd"] for e in llm.read_trace()
            if not e.get("cached") and not e.get("fake") and e.get("status") == "ok" and e.get("request_hash")}
    hashes = [a.get(key) for a in chosen.get("attempts", []) for key in ("request_hash", "review_request_hash")]
    return round(sum(paid.get(h, 0.0) for h in hashes), 6)


_MANIFEST_LOCK = threading.Lock()


def update_manifest(set_id: str, changes: dict) -> None:
    """Read-modify-write under a lock (sets render in parallel threads), then swap the file
    in whole, so a reader never sees it half written."""
    with _MANIFEST_LOCK:
        with MANIFEST_PATH.open(encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            fieldnames, rows = reader.fieldnames, list(reader)
        for r in rows:
            if r["id"] == set_id:
                r.update({k: str(v) for k, v in changes.items()})
        tmp = MANIFEST_PATH.with_suffix(".csv.tmp")
        with tmp.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        os.replace(tmp, MANIFEST_PATH)


def _prepare_figures(extracted: dict, english: dict[int, str], render_dir: Path) -> list[dict]:
    """The figures that can be printed, with their files copied next to the .tex. Problems
    with the rest are reported by figures.check()."""
    numbers = {p["number"] for p in extracted["problems"]}
    ready = []
    render_dir.mkdir(parents=True, exist_ok=True)
    for i, f in enumerate(extracted.get("figure_crops") or [], 1):
        if f.get("number") not in numbers:
            continue
        if f["kind"] == "text":
            labels = figures.latin_labels(f["text"], english.get(f["number"], "")) or {}
            text = "".join(labels.get(ch, ch) for ch in f["text"])
            if not figures.CYRILLIC.search(text):
                ready.append({**f, "text": text})
        elif f.get("path") and Path(f["path"]).exists():
            name = f"figure-{i}{Path(f['path']).suffix}"
            shutil.copyfile(f["path"], render_dir / name)
            ready.append({**f, "file": name})
    return ready


def render(set_id: str, output_root: str | None = None) -> dict:
    """Build, check and publish one set's PDF. `output_root` (e.g. "pilot") replaces the
    manifest's "output/" folder, so trial runs don't mix with the deliverables."""
    row = manifest_row(set_id)
    extracted = json.loads((WORK_DIR / set_id / "extracted.json").read_text(encoding="utf-8"))
    chosen_path = WORK_DIR / set_id / "translation.json"
    if not chosen_path.exists():
        raise RenderError(f"no translation yet: run `run.py translate {set_id}` first")
    chosen = json.loads(chosen_path.read_text(encoding="utf-8"))
    if chosen.get("fake"):
        raise RenderError("refusing to render a fake translation")

    render_dir = WORK_DIR / set_id / "render"
    english = {p.get("number"): p.get("text_en") or "" for p in chosen["translation"].get("problems", [])}
    figure_list = _prepare_figures(extracted, english, render_dir)
    pdf, log = compile_pdf(build_tex(row, extracted, chosen, figure_list), render_dir, set_id)
    problems, facts = check_pdf(pdf, row, extracted, chosen, log)
    if chosen.get("needs_review"):
        problems.append("the translation itself was marked needs_review")
    problems += [f"figure: {p}" for p in figures.check(extracted, english)]
    images = page_images(pdf, render_dir)

    out = Path(row["output_path"])
    if output_root:
        out = Path(output_root, *out.parts[1:])
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(pdf, out)
    sha = hashlib.sha256(out.read_bytes()).hexdigest()
    status = "done" if not problems else "needs_review"
    qa = {"set_id": set_id, "output_path": str(out), "output_sha256": sha, "status": status,
          "problems": problems, **facts, "model": chosen["model"], "prompt_version": chosen["prompt_version"],
          "rulings": chosen.get("rulings") or [],
          "used_fallback": chosen.get("used_fallback", False), "page_images": images,
          "control": chosen.get("control"), "control_flags": chosen.get("control_flags", []),
          "meaning_check": chosen.get("meaning_check"), "meaning_flags": chosen.get("meaning_flags", [])}
    (render_dir / "qa.json").write_text(json.dumps(qa, ensure_ascii=False, indent=2), encoding="utf-8")
    update_manifest(set_id, {
        "output_path": str(out), "output_sha256": sha, "output_problem_count": facts["problems_on_page"],
        "model": chosen["model"],
        "cost_usd": _translation_cost(set_id, chosen), "status": status,
    })
    return qa
