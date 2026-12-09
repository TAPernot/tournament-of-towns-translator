"""The renderer must escape text, refuse unsafe LaTeX, and its PDF checks must
catch a wrong page. The last test compiles real PDFs (skipped without tectonic)."""

import shutil

import pytest

from harness import render

ROW = {"id": "t", "tournament": "31", "years": "2009-2010", "round": "fall", "variant": "basic",
       "level": "senior", "date": "2009-10-18", "source_url": "https://example.org/p.php#x"}
EXTRACTED = {"classes": "10-11", "scoring_note_ru": None, "notes_ru": None, "problems": [
    {"number": 1, "points": 4, "text_ru": "Существуют ли a, b, что a^3 + b^3 = 100^{100}?", "author_ru": "М.В.Мурашкин"},
    {"number": 2, "points": 5, "text_ru": "Есть 40 гирь по 20 г.", "author_ru": ""},
]}
CHOSEN = {"model": "m", "prompt_version": "v3", "translation": {"notes_en": "", "problems": [
    {"number": 1, "text_en": "Do there exist $a, b$ with $a^3 + b^3 = 100^{100}$?", "author_en": "M. V. Murashkin"},
    {"number": 2, "text_en": "There are 40 weights of 20 g & 50% more.", "author_en": ""},
]}}


def test_plain_text_specials_are_escaped():
    assert render.to_latex("50% & #1_x") == r"50\% \& \#1\_x"


def test_line_break_becomes_forced_break():
    assert render.to_latex("pan.\n1) one\n2) two") == "pan. \\\\\n1) one \\\\\n2) two"


@pytest.mark.parametrize("evil", [r"$\input{/etc/passwd}$", r"$\write18{ls}$", "$^^5cinput$"])
def test_unsafe_latex_from_the_model_is_refused(evil):
    with pytest.raises(render.RenderError, match="allowed list"):
        render.to_latex(f"Let {evil} be given.")


def test_allowed_maths_passes_through():
    text = r"$AB \parallel DE$, $AB \ne DE$, $\frac{1}{2}$"
    assert render.to_latex(text) == text


def test_unknown_scoring_rule_stops_the_render():
    with pytest.raises(render.RenderError, match="unknown scoring rule"):
        render.build_tex(ROW, {**EXTRACTED, "scoring_note_ru": "Новое правило."}, CHOSEN)


def test_heading_comes_from_code():
    head = render.heading(ROW, EXTRACTED)
    assert head == {"series": "31st Tournament, 2009–2010", "round": "Autumn Round",
                    "paper": "Basic Paper (O-level), Senior: Grades 10–11", "date": "18 October 2009"}


@pytest.mark.skipif(not shutil.which("tectonic"), reason="tectonic not installed")
def test_pdf_checks_pass_good_page_and_catch_bad_one(tmp_path):
    pdf, log = render.compile_pdf(render.build_tex(ROW, EXTRACTED, CHOSEN), tmp_path / "good", "t")
    assert render.check_pdf(pdf, ROW, EXTRACTED, CHOSEN, log)[0] == []

    # A translation that lost "20" and an author: the PDF check must notice.
    bad = {**CHOSEN, "translation": {"notes_en": "", "problems": [
        {**CHOSEN["translation"]["problems"][0], "author_en": ""},
        {"number": 2, "text_en": "There are 40 weights.", "author_en": ""}]}}
    pdf, log = render.compile_pdf(render.build_tex(ROW, EXTRACTED, bad), tmp_path / "bad", "t")
    problems = render.check_pdf(pdf, ROW, EXTRACTED, CHOSEN, log)[0]
    assert any("numbers not on the page: ['20']" in p for p in problems)
    assert any("Murashkin" in p for p in problems)


def test_caret_notation_chain_prints_literally():
    from harness.render import to_latex
    assert to_latex("the expression $7^7^7$ and $a^{b^c}$") == \
        r"the expression $7\text{\textasciicircum}7\text{\textasciicircum}7$ and $a^{b^c}$"


def test_scoring_rule_wording_variants_match():
    from harness.render import SCORING_NOTES, scoring_key
    note = "Итог подводится по трем задачам, по которым достигнуты наилучшие результаты; очки за пункты одной задачи суммируются."
    assert scoring_key(note) in SCORING_NOTES
