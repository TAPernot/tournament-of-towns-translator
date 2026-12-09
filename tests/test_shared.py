"""Problems shared between the junior and senior paper are translated once. No model calls."""

import csv
import json

import pytest

from harness import llm, review, shared, translate

FIELDS = ["id", "tournament", "round", "variant", "date", "level", "kind"]
TEXT = "Пароль сейфа — хороший код. Можно ли открыть сейф быстрее чем за 7 попыток?"


@pytest.fixture
def world(tmp_path, monkeypatch):
    manifest = tmp_path / "manifest.csv"
    with manifest.open("w", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        for sid, level in (("t-junior", "junior"), ("t-senior", "senior")):
            w.writerow({"id": sid, "tournament": "31", "round": "fall", "variant": "basic",
                        "date": "2009-10-18", "level": level, "kind": "problem_set"})
    monkeypatch.setattr(shared, "MANIFEST_PATH", manifest)
    monkeypatch.setattr(shared, "WORK_DIR", tmp_path)
    monkeypatch.setattr(translate, "WORK_DIR", tmp_path)

    def write(sid, problems, translation=None, **chosen):
        (tmp_path / sid).mkdir(exist_ok=True)
        (tmp_path / sid / "extracted.json").write_text(json.dumps({"problems": problems, "notes_ru": None}))
        if translation is not None:
            (tmp_path / sid / "translation.json").write_text(json.dumps(
                {"model": "m", "prompt_version": translate.PROMPT_VERSION, "needs_review": False,
                 **chosen, "translation": {"problems": translation}}))
    return write


def junior(write, **chosen):
    write("t-junior", [{"number": 4, "text_ru": TEXT, "author_ru": "Д.В.Баранов"}],
          [{"number": 4, "text_en": "The safe's password is a good code. Is it possible to open the safe in fewer than 7 attempts?", "author_en": "D. V. Baranov",
            "translator_note": ""}], **chosen)


def senior(text=TEXT, author="Д.В.Баранов"):
    return [{"number": 1, "text_ru": text, "author_ru": author}]


def test_identical_problem_is_reused(world):
    junior(world)
    reused, notes = shared.find_reusable("t-senior", senior(), translate.PROMPT_VERSION)
    assert reused[1]["from_set"] == "t-junior" and reused[1]["from_number"] == 4
    assert reused[1]["text_en"] == "The safe's password is a good code. Is it possible to open the safe in fewer than 7 attempts?" and not notes


def test_spacing_differences_still_match(world):
    junior(world)
    reused, _ = shared.find_reusable("t-senior", senior(TEXT.replace(" ", "  \n")), translate.PROMPT_VERSION)
    assert 1 in reused


def test_near_match_is_translated_separately(world):
    junior(world)
    reused, _ = shared.find_reusable("t-senior", senior(TEXT.replace("7", "6")), translate.PROMPT_VERSION)
    assert reused == {}


def test_different_author_is_translated_separately(world):
    junior(world)
    assert shared.find_reusable("t-senior", senior(author="А.В.Шаповалов"), translate.PROMPT_VERSION)[0] == {}


@pytest.mark.parametrize("chosen, why", [({"needs_review": True}, "needs review"),
                                         ({"prompt_version": "v1"}, "prompt v1")])
def test_unclean_or_stale_junior_is_not_reused(world, chosen, why):
    junior(world, **chosen)
    reused, notes = shared.find_reusable("t-senior", senior(), translate.PROMPT_VERSION)
    assert reused == {} and why in notes[0]


def test_junior_never_reuses_from_senior(world):
    world("t-senior", senior(), [{"number": 1, "text_en": "x"}])
    assert shared.owner_sets("t-junior") == []


def test_translate_sends_and_reviews_only_the_unshared_problems(world, monkeypatch):
    junior(world)
    world("t-senior", senior() + [{"number": 2, "text_ru": "Докажите, что 2 + 2 = 4.", "author_ru": ""}])
    sent, reviewed = [], []

    def fake_call(messages, **kw):
        sent.append(messages[0]["content"])
        return {"text": json.dumps({"problems": [{"number": 2, "text_en": "Prove that 2 + 2 = 4.",
                                                  "author_en": "", "translator_note": ""}], "notes_en": ""}),
                "cost_usd": 0.001, "cached": False, "request_hash": "h"}
    monkeypatch.setattr(llm, "call_model", fake_call)
    monkeypatch.setattr(review, "review", lambda sid, probs, *a, **k: reviewed.append(
        [p["number"] for p in probs]) or {"flags": [], "model": "r", "request_hash": "r", "cost_usd": 0.0})

    result = translate.translate("t-senior", "senior", "m", reuse=True)
    assert "Пароль сейфа" not in sent[0] and "2 + 2" in sent[0]
    assert reviewed == [[2]]
    assert [p["number"] for p in result["translation"]["problems"]] == [1, 2]
    assert result["translation"]["problems"][0]["text_en"] == "The safe's password is a good code. Is it possible to open the safe in fewer than 7 attempts?"
    assert result["reused"] == {"1": {"from_set": "t-junior", "from_number": 4, "model": "m"}}
    assert result["warnings"] == []
