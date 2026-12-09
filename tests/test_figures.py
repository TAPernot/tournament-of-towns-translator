"""Figures are copied from the Russian original and placed under their problem; anything
that can't be placed with confidence goes to needs_review."""

from harness import figures, render
from harness.pipeline import find_figures, html_to_text


def problems(*texts):
    return {"problems": [{"number": i + 1, "text_ru": t} for i, t in enumerate(texts)]}


def test_text_reference_to_a_figure_is_found():
    found = find_figures(problems("Докажите, что 2 + 2 = 4.", "Квадрат разрезан, как показано на рисунке."))
    assert found == ["problem 2 refers to a figure ('рисун')"]


def test_abbreviated_reference_is_found():
    assert find_figures(problems("Отрезки (см. рис.) равны."))


def test_image_in_html_is_found():
    assert find_figures(problems("Текст."), html='<p>Текст.</p><IMG SRC="31p3.gif">') == ["1 image(s) in the HTML source"]


def test_plain_problems_have_no_figure():
    assert find_figures(problems("Рисуют квадрат? Нет: Петя выписал числа."), html="<p>x</p>") == []


# --- which problem a figure belongs to

def test_figure_belongs_to_the_last_problem_above_its_middle():
    tops = [(1, 100.0), (2, 300.0), (3, 500.0)]
    assert figures.owner({"y0": 320, "y1": 420}, tops) == 2
    assert figures.owner({"y0": 250, "y1": 380}, tops) == 2   # starts beside problem 1's end
    assert figures.owner({"y0": 10, "y1": 60}, tops) is None


def test_problem_tops_need_numbers_in_order_in_one_column():
    words = [{"text": "1.", "x0": 50, "y0": 100}, {"text": "2.", "x0": 50, "y0": 200},
             {"text": "7.", "x0": 200, "y0": 150},   # a number inside the text, not a problem mark
             {"text": "3.", "x0": 50, "y0": 300}]
    assert figures.problem_tops(words) == [(1, 100), (2, 200), (3, 300)]


# --- text drawings with Cyrillic labels

def test_cyrillic_labels_map_to_letters_the_translation_uses():
    assert figures.latin_labels("К---М", "Points $K$ and $M$ are marked.") == {"К": "K", "М": "M"}


def test_label_the_translation_does_not_use_is_refused():
    assert figures.latin_labels("Б---Ж", "Points $B$ and $C$.") is None


# --- check

EXTRACTED = {"problems": [{"number": 1, "text_ru": "x"}, {"number": 2, "text_ru": "Куб (см. рисунок)."}],
             "figures": ["problem 2 refers to a figure ('рисун')"]}


def crop(**kw):
    return {"number": 2, "kind": "pdf", "path": "f.pdf", "width": 100, "height": 80, "russian": [], **kw}


def test_matched_crop_passes():
    assert figures.check({**EXTRACTED, "figure_crops": [crop()]}, {}) == []


def test_unmatched_crop_is_flagged():
    assert any("could not be matched" in p for p in figures.check({**EXTRACTED, "figure_crops": [crop(), crop(number=None)]}, {}))


def test_reference_without_a_crop_is_flagged():
    assert any("refers to a figure" in p for p in figures.check({**EXTRACTED, "figure_crops": [crop(number=1)]}, {}))


def test_russian_text_in_a_crop_is_flagged():
    assert any("Russian text" in p for p in figures.check({**EXTRACTED, "figure_crops": [crop(russian=["угол"])]}, {}))


def test_images_but_no_crops_is_flagged():
    assert figures.check({"problems": EXTRACTED["problems"], "figures": ["1 image(s) in the HTML source"]}, {})


def test_unconverted_image_is_flagged():
    assert any("converted" in p for p in figures.check({**EXTRACTED, "figure_crops": [crop(kind="image", path=None)]}, {}))


# --- <PRE> blocks in HTML sources

def test_pre_drawing_is_a_figure_and_leaves_the_text():
    html = "<p>Задача 5. Отмечены клетки (см. рисунок).</p><pre>\n | | |\n - - -\n |o| |\n</pre>"
    text, warnings, found, drawings = html_to_text(html)
    assert found and not warnings and drawings[0]["kind"] == "text"
    assert "|o|" not in text and drawings[0]["marker"] in text


def test_pre_drawing_keeps_the_first_lines_indent():
    html = "<p>Задача 5. См. рисунок.</p><PRE>\r\n\r\n  | | |\r\n - - - \r\n  |o| |\r\n</PRE>"
    assert html_to_text(html)[3][0]["text"] == "  | | |\n - - -\n  |o| |"


def test_pre_formula_stays_in_text_with_a_warning():
    html = "<p>Задача 1. Дано:</p><pre>\n     1\na = ---\n     2\n</pre>"
    text, warnings, found, drawings = html_to_text(html)
    assert not found and not drawings and any("formula" in w for w in warnings)
    assert "a = ---" in text


def test_pre_holding_the_whole_sheet_is_ordinary_text():
    html = "<pre>баллы  задачи\n 1. Первая задача.\n 2. Вторая задача.\n</pre>"
    text, warnings, found, drawings = html_to_text(html)
    assert not found and not warnings and not drawings


# --- printing

ROW = {"id": "t", "tournament": "43", "years": "2021-2022", "round": "fall", "variant": "basic",
       "level": "junior", "date": "2021-10-10", "source_url": "https://example.org/x.pdf"}
SHEET = {"classes": "8-9", "scoring_note_ru": None, "notes_ru": None, "date": "2021-10-10",
         "problems": [{"number": 2, "points": 5, "text_ru": "Дан куб.", "author_ru": "О"}]}
CHOSEN = {"model": "m", "prompt_version": "v6",
          "translation": {"notes_en": "", "problems": [{"number": 2, "text_en": "A cube is given.", "author_en": "O"}]}}


def test_figure_is_placed_under_its_problem_with_a_footer_note():
    tex = render.build_tex(ROW, SHEET, CHOSEN, [{**crop(), "file": "figure-1.pdf"}])
    assert "\\includegraphics[width=100pt]{figure-1.pdf}" in tex and "\\usepackage{graphicx}" in tex
    assert tex.index("A cube is given.") < tex.index("figure-1.pdf")
    assert "copied from the Russian original" in tex


def test_text_drawing_is_printed_verbatim():
    tex = render.build_tex(ROW, SHEET, CHOSEN, [{"number": 2, "kind": "text", "text": " |o|\n - -"}])
    assert "\\begin{verbatim}\n |o|\n - -\n\\end{verbatim}" in tex and "\\begin{minipage}{2.6em}" in tex and "graphicx" not in tex


def test_no_figures_no_graphicx_and_no_note():
    tex = render.build_tex(ROW, SHEET, CHOSEN)
    assert "graphicx" not in tex and "copied from the Russian" not in tex


def test_russian_lettered_list_maps_to_a_b_c():
    english = "The cat starts at K, the mouse at M, in mazes A, B and C."
    assert figures.latin_labels("А Б В К М", english) == {"А": "A", "Б": "B", "В": "C", "К": "K", "М": "M"}


def test_crop_stops_short_of_an_author_line_below_the_figure():
    box = {"x0": 459, "y0": 399, "x1": 540, "y1": 483,
           "avoid": [{"x0": 455.2, "y0": 486.2, "x1": 509.7, "y1": 496.9}]}   # 42nd autumn
    x0, y0, x1, y1 = figures.crop_rect(box)
    assert y1 < 486.2 and (x0, y0, x1) == (457, 397, 542)
