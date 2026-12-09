"""The meaning check: prompt building and reading the reviewer's reply. No model calls."""

import json

import pytest

from harness import review, translate

SOURCE = [{"number": 3, "text_ru": "каждый следующий квадрат касается предыдущего вершиной к вершине",
           "author_ru": ""}]
REPLY = {"problems": [{"number": 3, "text_en": "each successive square touches the previous one at a vertex"}]}


def test_prompt_pairs_russian_with_english_and_has_no_open_slots():
    prompt = review.build_messages(SOURCE, REPLY)[0]["content"]
    assert "вершиной к вершине" in prompt and "at a vertex" in prompt
    assert "{{" not in prompt and "changelog" not in prompt


def test_pdf_source_gets_the_page_image_and_the_extraction_note(tmp_path):
    image = tmp_path / "p.png"
    image.write_bytes(b"\x89PNG")
    parts = review.build_messages(SOURCE, REPLY, [str(image)])[0]["content"]
    assert "extracted from a typeset PDF" in parts[0]["text"]
    assert parts[1]["type"] == "image_url"


def reply_with(**entry):
    return json.dumps({"problems": [{"number": 3, **entry}]})


def test_same_meaning_gives_no_issues():
    assert review.parse_review(reply_with(same_meaning=True, issues=[]), [3]) == {3: []}


def test_issues_are_kept():
    issue = {"kind": "changed", "russian": "вершиной к вершине", "english": "at a vertex", "explanation": "weaker"}
    assert review.parse_review(reply_with(same_meaning=False, issues=[issue]), [3]) == {3: [issue]}


def test_a_no_without_detail_still_counts_as_a_finding():
    assert len(review.parse_review(reply_with(same_meaning=False, issues=[]), [3])[3]) == 1


def test_issues_listed_under_a_yes_are_not_ignored():
    issue = {"kind": "missing", "russian": "всего n сомножителей", "english": "", "explanation": "dropped"}
    assert review.parse_review(reply_with(same_meaning=True, issues=[issue]), [3])[3] == [issue]


def test_review_missing_a_problem_is_rejected():
    with pytest.raises(ValueError, match="expected"):
        review.parse_review(reply_with(same_meaning=True, issues=[]), [3, 4])


def test_unreadable_review_is_a_flag_not_a_pass(monkeypatch):
    monkeypatch.setattr(review.llm, "call_model", lambda *a, **k: {"text": "sorry", "cost_usd": 0.0,
                                                                     "cached": False, "request_hash": "x"})
    result = review.review("s", SOURCE, REPLY)
    assert result["flags"] and "not done" in result["flags"][0]


def test_meaning_flags_make_a_translation_fail():
    result = {"warnings": [], "control_flags": [], "meaning_flags": ["problem 3: meaning check: changed"]}
    assert translate.failed(result) == ["problem 3: meaning check: changed"]
