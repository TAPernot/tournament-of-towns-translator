"""Finding sections on tournament pages, including the website's own mistakes.

Each test page copies a quirk seen on turgor.ru (noted per test).
"""

from harness.inventory import count_problems, find_section, page_sections


def section(anchor, heading, body="Задача 1.(3) Текст задачи. Задача 2.(4) Ещё одна задача."):
    return f"<A name={anchor}></A>\n{heading}\n<P>{body}\n"


def link(**kwargs):
    return {"round": None, "variant": None, "level": None, "date": None, **kwargs}


def test_exact_anchor():
    page = section("turnir10otm", "Осенний тур 1988 г. 7-8 кл., тренировочный вариант.")
    position, note = find_section(page_sections(page), "turnir10otm", link())
    assert position == 0 and note == ""


def test_cyrillic_lookalike_anchor():
    # 14th Tournament: "turnir14vоm" is typed with a Cyrillic "о".
    page = section("turnir14vоm", "Весенний тур 14 марта 1993 г. 8-9 кл., основной вариант.")
    position, note = find_section(page_sections(page), "turnir14vom", link())
    assert position == 0 and "Cyrillic" in note


def test_prefixed_anchor():
    # 4th Tournament: the index asks for #tur2lm, the page says "turnir4tur2lm".
    page = section("turnir4tur2lm", 'Вариант "Л" состоит из первых трёх задач')
    position, note = find_section(page_sections(page), "tur2lm", link())
    assert position == 0 and "named differently" in note


def test_missing_anchor_matched_by_heading_and_date():
    # 9th Tournament: spring sections reuse the autumn anchor names, so #turnir9vm
    # doesn't exist. Two spring 7-8 sections exist; the index date picks the right one.
    page = (section("turnir9om", "Осенний тур 22 ноября 1987 г. 7-8 кл.")
            + section("turnir9tm", "Тренировочный тур. Весна 1988 г. 7-8 кл.")
            + section("turnir9om", "Весенний тур 20 марта 1988 г. 7-8 кл."))
    sections = page_sections(page)
    assert find_section(sections, "turnir9om", link())[0] == 0  # first occurrence = autumn
    position, note = find_section(sections, "turnir9vm",
                                  link(round="spring", level="junior", date="1988-03-20"))
    assert position == 2 and "missing" in note


def test_no_match_is_reported_not_guessed():
    page = (section("a", "Весенний тур 1988 г. 7-8 кл.") + section("b", "Весенний тур 1988 г. 7-8 кл."))
    position, note = find_section(page_sections(page), "zzz", link(round="spring", level="junior"))
    assert position is None and "not found" in note


def test_back_to_back_anchors_share_one_section():
    # 30th Tournament: "<A name=turnir30oom><A name=turnir30oos>" then one block.
    page = "<A name=turnir30oom><A name=turnir30oos>\nОсенний тур, 8 - 9 и 10 - 11 классы\nДоступен в PDF"
    sections = page_sections(page)
    assert len(sections) == 1 and sections[0]["anchors"] == ["turnir30oom", "turnir30oos"]
    assert find_section(sections, "turnir30oom", link())[0] == 0


def test_count_problems_styles():
    assert count_problems("      1. Текст\n      2. Текст\n") == 2
    assert count_problems("Задача 1.(3) а Задача 2.(4) б Задача 3. в") == 3
    assert count_problems("Задача 1т.(8) а Задача 2т.(8) б") == 2  # 4th Tournament numbering
