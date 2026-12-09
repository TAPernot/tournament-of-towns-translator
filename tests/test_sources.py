"""Russian originals for 37-48, the TeX-sourced 30th autumn paper, and the checks they needed."""

from harness import controls, extract_pdf, inventory, render, tex_source, translate


def test_english_pdf_maps_to_russian_original():
    assert (inventory.russian_original("https://www.turgor.ru/en/problems/37/fall-37-A-eng-auth.pdf")
            == "https://www.turgor.ru/problems/37/os-37-sl-avt.pdf")
    assert (inventory.russian_original("https://www.turgor.ru/en/problems/38/spring-38-O-eng-auth.pdf")
            == "https://www.turgor.ru/problems/38/vs-38-baz-avt.pdf")
    assert (inventory.russian_original("https://www.turgor.ru/en/problems/37/spr-37-O-eng-auth.pdf")
            == "https://www.turgor.ru/problems/37/vs-37-baz-avt.pdf")


def test_solutions_and_other_links_have_no_russian_original():
    assert inventory.russian_original("https://www.turgor.ru/en/problems/41/fall-41-O-eng-sol.pdf") is None
    assert inventory.russian_original("https://www.turgor.ru/problems/31/os31sl.pdf") is None


def test_tex_preamble_is_converted_and_text_untouched():
    raw = ("\\documentstyle[12pt]{article}\n\\begin{document}\nпо тр\\\"ем задачам $\\frac12$\n"
           "\\end{document}\n").encode("cp866")
    tex = tex_source.to_latex2e(tex_source.decode(raw))
    assert "\\documentstyle" not in tex and "\\documentclass[12pt]{article}" in tex
    assert "по трём задачам $\\frac12$" in tex


def test_tex_encoding_is_detected():
    assert tex_source.decode("Задача про камни".encode("cp1251")) == "Задача про камни"
    assert tex_source.decode("Задача про камни".encode("cp866")) == "Задача про камни"


def _sheet(*lines):
    return "\n".join(["баллы   задачи", ""] + list(lines))


def test_single_space_after_problem_and_part_number():
    page = _sheet(
        "          1. Будем называть многоугольник выдающимся, если он не является",
        "              прямоугольником и из его копий можно сложить подобный ему.",
        "   2      а) Придумайте выдающийся многоугольник из 4 клеток.",
        "   3      б) При каких n > 4 существует такой многоугольник?",
        "                                                                     Егор Бакаев",
    )
    result = extract_pdf.extract([page])
    assert [p["number"] for p in result["problems"]] == [1]
    assert result["problems"][0]["points"] == 5


def test_long_author_list_and_figure_labels():
    page = _sheet(
        "          1.   Докажите, что сумма площадей первых трёх треугольников равна",
        "   6           сумме площадей других трёх треугольников.",
        "                         Мехрин Мустафазаде, Джамал Касымов          A        B",
    )
    p = extract_pdf.extract([page])["problems"][0]
    assert p["author_ru"] == "Мехрин Мустафазаде, Джамал Касымов"
    assert p["text_ru"].endswith("треугольников.")


def test_bracketed_author_loses_brackets():
    page = _sheet(
        "         1.   На шахматной доске расставлено 100 не бьющих друг друга ферзей.",
        "   4          Докажите, что в каждом угловом квадрате есть ферзь.",
        "                                                                        (А.Грибалко)",
    )
    assert extract_pdf.extract([page])["problems"][0]["author_ru"] == "А.Грибалко"


def test_sheet_without_any_author_is_a_note():
    page = _sheet("         1.   На плоскости даны шесть точек. Можно ли их разбить?",
                  "   3          Всегда ли можно разбить эти точки на две тройки?")
    result = extract_pdf.extract([page])
    assert not [w for w in result["warnings"] if "author" in w]
    assert "the source gives no author for any problem" in result["info"]


def test_flattened_fraction_is_not_a_lost_number():
    src = [{"number": 1, "text_ru": "Известно, что a1 + ... + an ≤ 12 . Докажите, что произведение < 2.",
            "author_ru": ""}]
    reply = {"problems": [{"number": 1, "author_en": "",
                           "text_en": r"It is known that $a_1+\dots+a_n \le \frac{1}{2}$. Prove that the product is $<2$."}]}
    assert not [w for w in translate.check(src, reply) if "numbers missing" in w]


def test_russian_number_words_only_excuse_extra_numbers():
    assert controls.numbers_in("на какой из двух чаш", russian_words=True) == ["2"]
    assert controls.numbers_in("на какой из двух чаш") == []


def test_plain_text_dots_render_as_ellipsis():
    assert render.to_latex(r"1, 2, 1, 2, 3, \dots)") == r"1, 2, 1, 2, 3, \ldots{})"
    assert r"\textbackslash" in render.to_latex(r"a \foo b")  # anything else is still escaped
