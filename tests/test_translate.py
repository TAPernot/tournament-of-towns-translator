"""The translation checks must catch typical model mistakes. No model calls."""

import pytest

from harness.translate import build_prompt, check, parse_reply

SOURCE = [{"number": 3, "text_ru": "Существуют ли такие натуральные числа a, b, c, d, что "
                                     "a^3 + b^3 + c^3 + d^3 = 100^{100}?", "author_ru": "М.В.Мурашкин"}]
GOOD = {"number": 3, "text_en": "Do there exist positive integers $a, b, c, d$ such that "
                                "$a^3 + b^3 + c^3 + d^3 = 100^{100}$?",
        "author_en": "M. V. Murashkin", "translator_note": ""}


def reply(**changes):
    return {"problems": [{**GOOD, **changes}], "notes_en": ""}


def test_good_translation_passes():
    assert check(SOURCE, reply()) == []


def test_lost_number_is_caught():
    bad = reply(text_en="Do there exist positive integers $a, b, c, d$ with $a^3+b^3+c^3+d^3 = 10^{10}$?")
    assert any("numbers missing" in w for w in check(SOURCE, bad))


def test_wrong_problem_numbers_are_caught():
    assert "do not match" in check(SOURCE, reply(number=4))[0]


def test_untranslated_russian_is_caught():
    assert any("Russian letters" in w for w in check(SOURCE, reply(author_en="М. В. Мурашкин")))


def test_broken_formula_is_caught():
    bad = reply(text_en=GOOD["text_en"].replace("$?", "?"))
    assert any("unbalanced $" in w for w in check(SOURCE, bad))


def test_added_solution_is_caught():
    bad = reply(text_en=GOOD["text_en"] + " Answer: yes, take a = b = c = d.")
    assert any("solution, hint or answer" in w for w in check(SOURCE, bad))


def test_translator_note_is_surfaced():
    assert any("translator note" in w for w in check(SOURCE, reply(translator_note="ambiguous")))


def test_unescaped_latex_in_json_is_repaired():
    # Seen from google/gemini-2.5-flash: single backslashes inside JSON strings.
    raw = r'{"problems": [{"number": 1, "text_en": "$AB \parallel DE$, $AB \ne DE$, $\frac{1}{2}$"}]}'
    text = parse_reply(raw)["problems"][0]["text_en"]
    assert text == r"$AB \parallel DE$, $AB \ne DE$, $\frac{1}{2}$"


def test_correctly_escaped_latex_is_untouched():
    raw = r'{"problems": [{"number": 1, "text_en": "$AB \\ne DE$\n(a) next"}]}'
    assert parse_reply(raw)["problems"][0]["text_en"] == "$AB \\ne DE$\n(a) next"


def test_line_break_outside_formulas_is_kept():
    # Seen from claude-haiku-5.5: a real "\n" before a capitalised word, outside any formula.
    raw = r'{"problems": [{"number": 3, "text_en": "3) touches vertex to vertex.\nDetermine $a \ne b$"}]}'
    assert parse_reply(raw)["problems"][0]["text_en"] == "3) touches vertex to vertex.\nDetermine $a \\ne b$"


def test_mangled_latex_is_caught():
    bad = reply(text_en=GOOD["text_en"].replace("such", "\f such"))
    assert any("control characters" in w for w in check(SOURCE, bad))


def test_reply_inside_code_fence_is_read():
    assert parse_reply('```json\n{"problems": []}\n```') == {"problems": []}


def test_prompt_contains_source_but_not_metadata_requests():
    extracted = {"problems": [{"number": 3, "text_ru": SOURCE[0]["text_ru"], "author_ru": "М.В.Мурашкин",
                               "points": 4}], "notes_ru": None}
    prompt = build_prompt(extracted, "senior")
    assert "100^{100}" in prompt and "older" in prompt
    assert '"points"' not in prompt  # points come from code, not from the model
    assert "changelog" not in prompt  # the human header is stripped


def test_empty_reply_is_a_clear_error():
    # Seen from deepseek-v4.1-flash: all tokens spent on reasoning, content None.
    with pytest.raises(ValueError, match="no text"):
        parse_reply(None)


TWO_TENS = [{"number": 2, "text_ru": "Выбрали 10 гирь, затем ещё 10 гирь.", "author_ru": ""}]


def test_number_lost_once_of_twice_is_caught():
    bad = {"problems": [{"number": 2, "text_en": "Some weights were chosen, then 10 more weights.",
                         "author_en": "", "translator_note": ""}]}
    assert any("['10']" in w for w in check(TWO_TENS, bad))


def test_number_written_as_word_still_counts():
    ok = {"problems": [{"number": 2, "text_en": "Ten weights were chosen, then 10 more weights.",
                        "author_en": "", "translator_note": ""}]}
    assert check(TWO_TENS, ok) == []


def test_solution_in_the_problem_itself_is_not_flagged():
    # 27th Tournament: "имеет ли решение в целых числах" = "does it have a solution in integers".
    src = [{"number": 1, "text_ru": "Имеет ли решение в целых числах неравенство n^2 < a^3?", "author_ru": ""}]
    ok = {"problems": [{"number": 1, "text_en": "Does the inequality $n^2 < a^3$ have a solution in integers?",
                        "author_en": "", "translator_note": ""}]}
    assert check(src, ok) == []
