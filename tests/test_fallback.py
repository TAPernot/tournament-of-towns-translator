"""The backup model is used only when the default fails. No model calls."""

import pytest

from harness import llm, translate


def fake_result(model, warnings=(), flags=()):
    return {"model": model, "warnings": list(warnings), "control_flags": list(flags), "fake": True,
            "path": f"{model}.json", "translation": {}}


@pytest.fixture
def run_with(monkeypatch, tmp_path):
    monkeypatch.setattr(translate, "WORK_DIR", tmp_path)
    (tmp_path / "s").mkdir()

    def setup(outcomes):
        calls = []

        def fake_translate(set_id, level, model, numbers, fake, reuse=False):
            calls.append(model)
            outcome = outcomes[model]
            if isinstance(outcome, Exception):
                raise outcome
            return outcome
        monkeypatch.setattr(translate, "translate", fake_translate)
        return calls
    return setup


def test_backup_not_called_when_default_passes(run_with):
    calls = run_with({"main": fake_result("main"), "backup": fake_result("backup")})
    result = translate.translate_with_fallback("s", "junior", models=("main", "backup"))
    assert calls == ["main"] and result["model"] == "main" and not result["used_fallback"]


def test_translator_note_alone_does_not_trigger_backup(run_with):
    calls = run_with({"main": fake_result("main", ["problem 2: translator note: unclear"]),
                      "backup": fake_result("backup")})
    translate.translate_with_fallback("s", "junior", models=("main", "backup"))
    assert calls == ["main"]


@pytest.mark.parametrize("main", [
    fake_result("main", ["could not read the reply as JSON: no text"]),
    fake_result("main", flags=["problem 2: numbers in ours but not the official text: ['30']"]),
    llm.ModelError("OpenRouter returned 503"),
])
def test_backup_used_when_default_fails(run_with, main):
    run_with({"main": main, "backup": fake_result("backup")})
    result = translate.translate_with_fallback("s", "junior", models=("main", "backup"))
    assert result["model"] == "backup" and result["used_fallback"] and not result["needs_review"]


def test_both_failing_keeps_least_bad_and_asks_for_review(run_with):
    run_with({"main": fake_result("main", ["a", "b"]), "backup": fake_result("backup", ["c"])})
    result = translate.translate_with_fallback("s", "junior", models=("main", "backup"))
    assert result["model"] == "backup" and result["needs_review"]


def test_budget_stop_is_not_swallowed(run_with):
    run_with({"main": llm.BudgetExceeded("limit"), "backup": fake_result("backup")})
    with pytest.raises(llm.BudgetExceeded):
        translate.translate_with_fallback("s", "junior", models=("main", "backup"))


def test_meaning_finding_is_repaired_not_switched(run_with, monkeypatch):
    from harness import repair
    main = {**fake_result("main"), "meaning_flags": ['problem 3: meaning check: changed: "a" -> "b"']}
    calls = run_with({"main": main, "backup": fake_result("backup")})
    seen = {}

    def fake_repair(set_id, level, result, findings, backup_models=(), fake=None):
        seen.update(findings=findings, backups=backup_models)
        return {**result, "meaning_flags": [], "repairs": [{"number": 3}]}, [{"model": "main", "step": "repair"}]
    monkeypatch.setattr(repair, "repair_and_escalate", fake_repair)
    result = translate.translate_with_fallback("s", "junior", models=("main", "backup"))
    assert calls == ["main"]  # no whole-set backup
    assert seen == {"findings": {3: ['changed: "a" -> "b"']}, "backups": ("backup",)}
    assert result["repairs"] and not result["needs_review"] and not result["used_fallback"]


def test_unspecific_meaning_failure_still_uses_whole_set_backup(run_with):
    main = {**fake_result("main"), "meaning_flags": ["meaning check not done: unreadable reply"]}
    run_with({"main": main, "backup": {**fake_result("backup"), "meaning_flags": []}})
    result = translate.translate_with_fallback("s", "junior", models=("main", "backup"))
    assert result["model"] == "backup" and result["used_fallback"]


def test_disagreement_record_is_kept_on_a_tie(run_with, monkeypatch):
    from harness import repair
    flag = 'problem 3: meaning check: changed: "a" -> "b"'
    run_with({"main": {**fake_result("main"), "meaning_flags": [flag]}, "backup": fake_result("backup")})
    monkeypatch.setattr(repair, "repair_and_escalate", lambda *a, **k: (
        {**fake_result("main"), "meaning_flags": [flag, "problem 3: translator disagrees with the meaning check: x"],
         "repairs": [], "disagreements": [{"number": 3, "reason": "x"}]}, []))
    result = translate.translate_with_fallback("s", "junior", models=("main", "backup"))
    assert result["disagreements"] and result["needs_review"]
