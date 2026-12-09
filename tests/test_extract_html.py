"""The rule-based extractor must reproduce the hand-written expected answers."""

import json
from pathlib import Path

import pytest

from harness.extract_html import extract

FIXTURES = Path(__file__).parent / "fixtures"
SETS = ["31-fall-basic-junior", "31-fall-basic-senior"]


def load(set_id):
    source = (FIXTURES / "sources" / f"{set_id}.txt").read_text(encoding="utf-8")
    expected = json.loads((FIXTURES / "expected" / f"{set_id}.json").read_text(encoding="utf-8"))
    return extract(source, set_id), expected


@pytest.mark.parametrize("set_id", SETS)
def test_header_matches(set_id):
    result, expected = load(set_id)
    assert result["date"] == expected["date"]
    assert result["classes"] == expected["classes"]
    assert result["variant"] == expected["variant"]
    assert expected["scoring_note_contains"] in result["scoring_note_ru"]


@pytest.mark.parametrize("set_id", SETS)
def test_problems_match(set_id):
    result, expected = load(set_id)
    assert result["warnings"] == []
    assert len(result["problems"]) == len(expected["problems"])
    for got, want in zip(result["problems"], expected["problems"]):
        assert got["number"] == want["number"]
        assert got["points"] == want["points"], f"problem {want['number']} points"
        assert got["author_ru"] == want["author"], f"problem {want['number']} author"
        assert got["text_ru"].startswith(want["starts_with"]), f"problem {want['number']} start"
        for number in want["numbers"]:
            assert number in got["text_ru"], f"problem {want['number']} lost the number {number}"


def test_points_column_not_mixed_into_text():
    result, _ = load("31-fall-basic-junior")
    # Problem 2's second source line starts with the points value "4".
    assert "выбрали 10 гирь" in result["problems"][1]["text_ru"]
    assert " 4 брали" not in result["problems"][1]["text_ru"]


def test_hyphenation():
    result, _ = load("31-fall-basic-junior")
    text = " ".join(p["text_ru"] for p in result["problems"])
    assert "выбрали" in text and "вы-брали" not in text      # line-break hyphen removed
    assert "Докажите" in text and "Докажи-те" not in text
    assert "какой-нибудь" in text                             # real hyphen kept


def test_senior_note_kept():
    result, expected = load("31-fall-basic-senior")
    assert expected["notes_contains"] in result["notes_ru"]
