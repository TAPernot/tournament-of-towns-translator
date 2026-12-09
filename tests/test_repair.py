"""Fix rather than switch: only flagged problems are corrected. No model calls."""

import json

import pytest

from harness import arbiter, llm, repair, review, translate

PROBLEMS = [
    {"number": 1, "text_ru": "Докажите, что 2 + 2 = 4.", "author_ru": ""},
    {"number": 3, "text_ru": "Каждый квадрат касается предыдущего вершиной к вершине.", "author_ru": ""},
]
REPLY = {"problems": [
    {"number": 1, "text_en": "Prove that 2 + 2 = 4.", "author_en": "", "translator_note": ""},
    {"number": 3, "text_en": "Each square touches the previous one at a vertex.", "author_en": "", "translator_note": ""},
], "notes_en": ""}
FIXED = "Each square touches the previous one vertex to vertex."
FLAG = 'problem 3: meaning check: changed: "вершиной к вершине" -> "at a vertex". Weaker.'


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(translate, "WORK_DIR", tmp_path)
    (tmp_path / "s" / "translations").mkdir(parents=True)
    (tmp_path / "s" / "extracted.json").write_text(json.dumps({"problems": PROBLEMS, "notes_ru": None}))
    calls, reviewed = [], []

    def setup(replies, review_flags):
        """replies: {step or model: reply text}; review_flags: list of {number: [flags]} per review call."""
        def fake_call(messages, *, model, step, **kw):
            calls.append((step, model, messages[0]["content"]))
            return {"text": replies[(step, model)], "cost_usd": 0.001, "cached": False, "request_hash": step}

        def fake_review(set_id, problems, reply, images=None, fake=None):
            numbers = [p["number"] for p in problems]
            reviewed.append(numbers)
            flags = review_flags.pop(0)
            return {"flags": [f for n in numbers for f in flags.get(n, [])], "model": "r",
                    "request_hash": f"r{len(reviewed)}", "cost_usd": 0.0}
        monkeypatch.setattr(llm, "call_model", fake_call)
        monkeypatch.setattr(review, "review", fake_review)
        return calls, reviewed
    return setup


def first_result():
    return {"set_id": "s", "model": "main", "prompt_version": translate.PROMPT_VERSION, "fake": False,
            "warnings": [], "control_flags": [], "meaning_flags": [FLAG], "translation": REPLY}


def repair_reply(changed, text):
    return json.dumps({"problems": [{"number": 3, "changed": changed, "text_en": text, "reason": "why"}]})


def test_findings_are_read_per_problem():
    assert repair.flagged_problems(first_result()) == {3: ['changed: "вершиной к вершине" -> "at a vertex". Weaker.']}


@pytest.mark.parametrize("change", [{"warnings": ["problem 1: numbers missing"]},
                                    {"control_flags": ["problem 1: points differ"]},
                                    {"meaning_flags": ["meaning check not done: unreadable reply"]}])
def test_other_failures_are_not_repairable(change):
    assert repair.flagged_problems({**first_result(), **change}) is None


def test_repair_fixes_only_the_flagged_problem(world):
    calls, reviewed = world({("repair", "main"): repair_reply(True, FIXED)}, [{}])
    result, attempts = repair.repair_and_escalate("s", "junior", first_result(), repair.flagged_problems(first_result()))
    texts = {p["number"]: p["text_en"] for p in result["translation"]["problems"]}
    assert texts == {1: "Prove that 2 + 2 = 4.", 3: FIXED}
    assert "2 + 2" not in calls[0][2]  # only problem 3 was sent
    assert reviewed == [[3]] and result["meaning_flags"] == [] and translate.failed(result) == []
    assert result["repairs"][0]["before"].endswith("at a vertex.") and attempts[0]["step"] == "repair"


ARBITER = ("arbiter", arbiter.MODEL)


def ruling(verdict, text):
    return json.dumps({"rulings": [{"number": 3, "verdict": verdict, "reason": "because", "text_en": text}]})


def test_disagreement_the_tie_break_cannot_settle_needs_a_person(world):
    world({("repair", "main"): repair_reply(False, REPLY["problems"][1]["text_en"]), ARBITER: "not json"}, [{}])
    result, _ = repair.repair_and_escalate("s", "junior", first_result(), repair.flagged_problems(first_result()))
    assert result["translation"]["problems"][1]["text_en"].endswith("at a vertex.")
    assert FLAG in result["meaning_flags"]
    assert any("translator disagrees" in f for f in translate.failed(result))


def test_still_flagged_goes_to_backup_for_that_problem_only(world):
    backup_text = json.dumps({"problems": [{"number": 3, "text_en": FIXED, "author_en": "", "translator_note": ""}]})
    calls, reviewed = world({("repair", "main"): repair_reply(True, "Each square touches the previous one at one of the corners."),
                             ("translate", "backup"): backup_text},
                            [{3: [FLAG]}, {}])
    result, attempts = repair.repair_and_escalate("s", "junior", first_result(), repair.flagged_problems(first_result()),
                                                  backup_models=("backup",))
    assert [c[:2] for c in calls] == [("repair", "main"), ("translate", "backup")]
    assert "2 + 2" not in calls[1][2]  # the backup sees problem 3 only
    assert result["translation"]["problems"][1]["text_en"] == FIXED
    assert result["problem_models"] == {"3": "backup"} and translate.failed(result) == []
    assert reviewed == [[3], [3]]


def test_backup_that_is_no_better_is_not_used(world):
    backup_text = json.dumps({"problems": [{"number": 3, "text_en": "Each square is next to the previous one.",
                                            "author_en": "", "translator_note": ""}]})
    world({("repair", "main"): repair_reply(True, "Each square touches the previous one at one of the corners."),
           ("translate", "backup"): backup_text, ARBITER: json.dumps({"rulings": []})}, [{3: [FLAG]}, {3: [FLAG]}])
    result, _ = repair.repair_and_escalate("s", "junior", first_result(), repair.flagged_problems(first_result()),
                                           backup_models=("backup",))
    assert result["problem_models"] == {} and translate.failed(result)


def test_tie_break_upholds_the_translation(world):
    calls, _ = world({("repair", "main"): repair_reply(False, REPLY["problems"][1]["text_en"]),
                      ARBITER: ruling("translation_ok", REPLY["problems"][1]["text_en"])}, [{}])
    result, attempts = repair.repair_and_escalate("s", "junior", first_result(), repair.flagged_problems(first_result()))
    assert translate.failed(result) == [] and result["disagreements"] == []
    assert result["translation"]["problems"][1]["text_en"].endswith("at a vertex.")
    r = result["rulings"][0]
    assert (r["number"], r["verdict"], r["by"]) == (3, "translation_ok", arbiter.MODEL)
    assert "kept its English" in r["translator_reply"] and r["findings"]
    assert calls[-1][:2] == ARBITER and "2 + 2" not in calls[-1][2]  # only the disputed problem is sent
    assert attempts[-1]["settled"] == [3]


def test_tie_break_sides_with_the_reviewer_and_its_english_is_used(world):
    world({("repair", "main"): repair_reply(False, REPLY["problems"][1]["text_en"]),
           ARBITER: ruling("reviewer_right", FIXED)}, [{}])
    result, _ = repair.repair_and_escalate("s", "junior", first_result(), repair.flagged_problems(first_result()))
    assert result["translation"]["problems"][1]["text_en"] == FIXED and translate.failed(result) == []
    assert result["rulings"][0]["before"].endswith("at a vertex.") and result["rulings"][0]["after"] == FIXED


def test_tie_break_correction_must_pass_the_code_checks(world):
    world({("repair", "main"): repair_reply(False, REPLY["problems"][1]["text_en"]),
           ARBITER: ruling("reviewer_right", "Each square touches the previous one вершиной к вершине.")}, [{}])
    result, _ = repair.repair_and_escalate("s", "junior", first_result(), repair.flagged_problems(first_result()))
    assert result["rulings"] == [] and result["translation"]["problems"][1]["text_en"].endswith("at a vertex.")
    assert any("failed the code checks" in f for f in translate.failed(result))


def test_still_flagged_repair_goes_to_the_tie_break(world):
    calls, _ = world({("repair", "main"): repair_reply(True, "Each square touches the previous one at one of the corners."),
                      ARBITER: ruling("reviewer_right", FIXED)}, [{3: [FLAG]}])
    result, _ = repair.repair_and_escalate("s", "junior", first_result(), repair.flagged_problems(first_result()))
    assert [c[:2] for c in calls] == [("repair", "main"), ARBITER]
    assert "changed its English" in result["rulings"][0]["translator_reply"]
    assert translate.failed(result) == []


def test_footer_names_the_tie_break_model():
    from tests.test_figures import CHOSEN, ROW, SHEET
    from harness import render
    chosen = {**CHOSEN, "rulings": [{"number": 2, "by": "anthropic/claude-sonnet-5.5", "verdict": "translation_ok"}]}
    tex = render.build_tex(ROW, SHEET, chosen)
    assert "disagreed (problem 2), a third model (anthropic/claude-sonnet-5.5) decided" in tex
    assert "third model" not in render.build_tex(ROW, SHEET, CHOSEN)
