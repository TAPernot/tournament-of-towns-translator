"""PDF extraction on the real 2009 advanced paper (text saved from pdftotext -layout).
No network, no poppler needed."""

from pathlib import Path

import pytest

from harness import extract_pdf, render

PAGES = Path("tests/fixtures/sources/31-fall-advanced.txt").read_text(encoding="utf-8").split("\f")


def test_each_age_group_finds_its_own_page():
    assert extract_pdf.pages_for(PAGES, "junior") == [1]
    assert extract_pdf.pages_for(PAGES, "senior") == [2]


@pytest.fixture(scope="module")
def junior():
    return extract_pdf.extract([PAGES[0]], "31-fall-advanced-junior")


@pytest.fixture(scope="module")
def senior():
    return extract_pdf.extract([PAGES[1]], "31-fall-advanced-senior")


def test_header(junior, senior):
    assert (junior["round"], junior["variant"], junior["classes"], junior["date"]) == \
        ("fall", "advanced", "8-9", "2009-10-25")
    assert senior["classes"] == "10-11"
    assert "баллы за пункты одной задачи суммируются" in junior["scoring_note_ru"]


def test_points_including_parts(junior, senior):
    # Checked against the page images.
    assert [p["points"] for p in junior["problems"]] == [4, 6, 6, 6, 9, 10, 14]
    assert junior["problems"][4]["part_points"] == {"а": 2, "б": 7}
    assert [p["points"] for p in senior["problems"]] == [4, 6, 7, 9, 9, 12, 14]


def test_authors(junior, senior):
    assert [p["author_ru"] for p in junior["problems"]] == [
        "Е.Н.Горинов", "М.В.Мурашкин", "В.В.Произволов", "В.В.Произволов", "А.В.Шаповалов",
        "И.Пак, Ю.Рабинович", "Фольклор, предложил А.В.Шаповалов"]
    assert senior["problems"][6]["author_ru"] == "Л.Брагинский, Д.Фомин, П.Коган"


def test_text_is_joined_and_parts_kept(junior):
    p2, p5 = junior["problems"][1]["text_ru"], junior["problems"][4]["text_ru"]
    assert "противоположных" in p2 and "про-" not in p2          # line-break hyphen undone
    assert "\nа) это можно сделать" in p5 and "\nб) если" in p5  # parts on their own lines
    assert not any(ch.isdigit() for ch in p5.split("\n")[1][:3])  # points column not mixed in


def test_formula_fragments_are_flagged_not_guessed(junior, senior):
    assert junior["warnings"] == []
    assert len(senior["warnings"]) == 1 and "problem 4" in senior["warnings"][0]


def test_scoring_rule_lookup_ignores_yo_and_its_encoding():
    decomposed = "Итог подводится по трём задачам, по которым достигнуты наилучшие результаты"
    assert render.scoring_key(decomposed) in render.SCORING_NOTES
