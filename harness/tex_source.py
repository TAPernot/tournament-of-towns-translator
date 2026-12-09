"""Turn a published Russian TeX source into a PDF, so the normal PDF reader can extract it.

Only one paper needs this: the 30th autumn advanced paper (26 Oct 2008). The archive
links a PostScript file (os30os.ps, bitmap fonts, no usable text) and also publishes
its TeX source (os30os.tex). The TeX is LaTeX 2.09 in a DOS Cyrillic encoding
(cp866), so it is converted in code, never edited by hand:
  - the bytes are decoded as cp866 or cp1251, whichever gives Russian text
  - the LaTeX 2.09 preamble line becomes a LaTeX2e one with a Unicode Cyrillic font
    (Tectonic is XeTeX-based and can't load the old 8-bit Cyrillic fonts)
  - \\"е and \\"Е become ё and Ё
  - A4 paper, as the original was laid out for it (on Letter the last line is cut off)
Everything else, including the text, points, authors and formulas, is untouched.
The compiled PDF has the same "points | problems" table as the later Russian PDFs.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

PREAMBLE = (
    "\\documentclass[12pt]{article}\n"
    "\\usepackage{fontspec}\n"
    "\\setmainfont{cmunrm.otf}[BoldFont=cmunbx.otf,ItalicFont=cmunti.otf,SlantedFont=cmunsl.otf]\n"
    "\\usepackage[russian]{babel}\n"
    # A4 paper only; the original's own margin settings follow unchanged.
    "\\paperwidth=210mm \\paperheight=297mm \\pdfpagewidth=\\paperwidth \\pdfpageheight=\\paperheight"
)
COMPILE_EPOCH = "1225000000"  # fixed, so the PDF is the same on every run


def decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        pass
    common = "оеаинтсрвл"  # the commonest Russian letters
    candidates = [raw.decode(enc, errors="replace") for enc in ("cp866", "cp1251")]
    return max(candidates, key=lambda t: sum(t.count(c) for c in common))


def to_latex2e(tex: str) -> str:
    style = re.search(r"\\documentstyle(\[[^\]]*\])?\{article\}", tex)
    if not style:
        raise ValueError("expected a LaTeX 2.09 \\documentstyle{article} line")
    tex = tex[: style.start()] + PREAMBLE + tex[style.end():]
    return tex.replace('\\"е', "ё").replace('\\"Е', "Ё")


def compile_pdf(raw: bytes, out_dir: Path, name: str = "source") -> Path:
    """Write <name>.tex (converted) and compile it to <name>.pdf in out_dir."""
    if not shutil.which("tectonic"):
        raise RuntimeError("tectonic is not installed (brew install tectonic)")
    out_dir.mkdir(parents=True, exist_ok=True)
    tex_path = out_dir / f"{name}.tex"
    tex_path.write_text(to_latex2e(decode(raw)), encoding="utf-8")
    proc = subprocess.run(
        ["tectonic", "--untrusted", "--chatter", "minimal", "--outdir", str(out_dir), str(tex_path)],
        capture_output=True, text=True, env={**os.environ, "SOURCE_DATE_EPOCH": COMPILE_EPOCH})
    pdf = out_dir / f"{name}.pdf"
    if proc.returncode != 0 or not pdf.exists():
        raise RuntimeError(f"TeX source did not compile: {(proc.stderr or proc.stdout)[-500:]}")
    return pdf
