"""The comparison with the official English edition must catch real differences
and tolerate the known quirks (number words, flattened superscripts). No network."""

import pytest

from harness import controls

EXTRACTED = {"problems": [
    {"number": 1, "points": 4, "text_ru": "Есть 40 гирь 1, 2, ..., 40 г. 10 гирь ... разность масс 20 г.", "author_ru": ""},
    {"number": 2, "points": 5, "text_ru": "Существуют ли a, b, c, d: a^3+b^3+c^3+d^3 = 100^{100}?", "author_ru": ""},
]}
OFFICIAL = {"points": [4, 5], "problems": [
    {"number": 1, "text": "There are forty weights: 1, 2, . . . , 40 grams. Ten weights ... differ by exactly 20 grams."},
    {"number": 2, "text": "Are there positive integers a, b, c and d such that a3 + b3 + c3 + d3 = 100100?"},
]}
GOOD = [
    {"number": 1, "text_en": "There are 40 weights of 1 g, 2 g, ..., 40 g. 10 weights ... a mass difference of 20 g."},
    {"number": 2, "text_en": "Do there exist positive integers $a, b, c, d$ such that $a^3+b^3+c^3+d^3 = 100^{100}$?"},
]


@pytest.fixture(autouse=True)
def fake_control(monkeypatch):
    monkeypatch.setattr(controls, "load_controls", lambda: {"set": {"control_url": "u"}})
    monkeypatch.setattr(controls, "read_control", lambda url, level=None: OFFICIAL)


def test_matching_translation_has_no_flags():
    # Number words ("forty", "Ten") and the flattened 100100 must not cause flags.
    assert controls.compare("set", EXTRACTED, GOOD)[0] == []


def test_changed_number_is_flagged_both_ways():
    bad = [GOOD[0] | {"text_en": GOOD[0]["text_en"].replace("20 g", "30 g")}, GOOD[1]]
    flags = controls.compare("set", EXTRACTED, bad)[0]
    assert any("not the official text: ['30']" in f for f in flags)
    assert any("official text but not ours: ['20']" in f for f in flags)


def test_points_mismatch_is_flagged():
    wrong_points = {"problems": [EXTRACTED["problems"][0] | {"points": 3}, EXTRACTED["problems"][1]]}
    assert any("points differ" in f for f in controls.compare("set", wrong_points, GOOD)[0])


def test_missing_problem_is_flagged():
    one_problem = {"problems": EXTRACTED["problems"][:1]}
    assert any("control has 2 problems" in f for f in controls.compare("set", one_problem, GOOD[:1])[0])


def test_no_control_means_no_flags(monkeypatch):
    monkeypatch.setattr(controls, "load_controls", lambda: {})
    assert controls.compare("other", EXTRACTED, GOOD) == ([], None)


def test_number_words_and_latex():
    assert controls.numbers_in("forty weights, Ten more") == ["40", "10"]
    assert controls.numbers_in(r"$AB \ne DE$ and $100^{100}$") == ["100", "100"]


def test_differences_already_in_the_official_edition_are_not_our_fault(monkeypatch):
    # The official text says "the other 9 jars"; the Russian never mentions 9. Not a flag.
    official = {"points": [], "problems": [{"number": 1, "text": "Pour from one jar into the other 9 jars."}]}
    monkeypatch.setattr(controls, "read_control", lambda url, level=None: official)
    extracted = {"problems": [{"number": 1, "points": 4, "text_ru": "Отлить из кувшина в остальные.", "author_ru": ""}]}
    flags, control = controls.compare("set", extracted, [{"number": 1, "text_en": "Pour into the other jars."}])
    assert flags == [] and "official only ['9']" in control["known_differences"][0]


def test_lost_number_still_flagged_on_top_of_baseline(monkeypatch):
    official = {"points": [], "problems": [{"number": 1, "text": "There are 40 weights and 9 jars."}]}
    monkeypatch.setattr(controls, "read_control", lambda url, level=None: official)
    extracted = {"problems": [{"number": 1, "points": 4, "text_ru": "Есть 40 гирь.", "author_ru": ""}]}
    flags, _ = controls.compare("set", extracted, [{"number": 1, "text_en": "There are some weights."}])
    assert flags == ["problem 1: numbers in the official text but not ours: ['40']"]


def test_points_difference_known_only_when_source_points_were_checked(monkeypatch):
    monkeypatch.setattr(controls, "load_controls",
                        lambda: {"set": {"control_url": "u", "source_points_checked": "4 5"}})
    official = {**OFFICIAL, "points": [4, 6]}
    monkeypatch.setattr(controls, "read_control", lambda url, level=None: official)
    flags, control = controls.compare("set", EXTRACTED, GOOD)
    assert flags == [] and "points differ" in control["known_differences"][0]
    # If extraction now gives different points than were checked, it is a flag again.
    changed = {"problems": [EXTRACTED["problems"][0] | {"points": 3}, EXTRACTED["problems"][1]]}
    assert any("points differ" in f for f in controls.compare("set", changed, GOOD)[0])


def test_spelled_out_extra_number_is_a_note_not_a_flag(monkeypatch):
    # 42nd autumn: "среди которых нет одинаковых" -> "no two of which are equal"; official: "distinct".
    extracted = {"problems": [{"number": 1, "points": 4, "text_ru": "Существуют ли 100 чисел, среди которых нет одинаковых?",
                               "author_ru": ""}]}
    official = {"points": [4], "problems": [{"number": 1, "text": "Do there exist 100 distinct integers?"}]}
    ours = [{"number": 1, "text_en": "Do there exist 100 integers, no two of which are equal?"}]
    monkeypatch.setattr(controls, "read_control", lambda url, level=None: official)
    flags, control = controls.compare("set", extracted, ours)
    assert flags == [] and any("spells out" in k for k in control["known_differences"])


def test_extra_digit_is_still_flagged(monkeypatch):
    extracted = {"problems": [{"number": 1, "points": 4, "text_ru": "Существуют ли 100 чисел?", "author_ru": ""}]}
    official = {"points": [4], "problems": [{"number": 1, "text": "Do there exist 100 distinct integers?"}]}
    monkeypatch.setattr(controls, "read_control", lambda url, level=None: official)
    flags, _ = controls.compare("set", extracted, [{"number": 1, "text_en": "Do there exist 102 integers?"}])
    assert any("['102']" in f for f in flags)


def test_digit_nouns_are_numbers():
    assert controls.numbers_in("все цифры — двойки", russian_words=True) == ["2"]
    assert controls.numbers_in("all digits are twos") == ["2"]


def test_polygon_names_are_numbers():
    assert controls.numbers_in("любого выпуклого девятиугольника", russian_words=True) == ["9"]
    assert controls.numbers_in("any convex nonagon") == ["9"]
