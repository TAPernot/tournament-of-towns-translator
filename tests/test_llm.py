"""The model-call layer: fake mode, caching, budget guard, cost recording, key safety.

No test touches the network or spends money.
"""

import json

import pytest

from harness import llm

MESSAGES = [{"role": "user", "content": "Переведите: задача"}]


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    """Point the trace and cache at a temp folder so tests never touch real logs."""
    monkeypatch.setattr(llm, "TRACE_PATH", tmp_path / "trace.jsonl")
    monkeypatch.setattr(llm, "CACHE_DIR", tmp_path / "llm_cache")
    monkeypatch.setattr(llm, "ENV_PATH", tmp_path / ".env")
    monkeypatch.setattr(llm, "SAFETY_LIMIT_USD", 4.00)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("TOT_FAKE_LLM", raising=False)


def call(content="x", **kwargs):
    messages = [{"role": "user", "content": content}]
    return llm.call_model(messages, model="test/model", set_id="test-set", step="test", **kwargs)


def test_fake_call_is_traced_and_charged_fake_money():
    result = call(fake=True, fake_response='{"ok": 1}')
    assert result["text"] == '{"ok": 1}'
    trace = llm.read_trace()
    assert len(trace) == 1 and trace[0]["fake"] is True and trace[0]["cost_usd"] == llm.FAKE_COST_USD
    assert llm.spent(fake=True) == pytest.approx(llm.FAKE_COST_USD)
    assert llm.spent(fake=False) == 0  # fake spend never counts as real spend


def test_identical_request_is_cached_and_free():
    call("same", fake=True)
    second = call("same", fake=True)
    assert second["cached"] is True and second["cost_usd"] == 0
    assert llm.spent(fake=True) == pytest.approx(llm.FAKE_COST_USD)  # charged once


def test_budget_guard_stops_before_the_limit(monkeypatch):
    monkeypatch.setattr(llm, "SAFETY_LIMIT_USD", 0.0025)  # room for two fake calls, not three
    call("a", fake=True)
    call("b", fake=True)
    with pytest.raises(llm.BudgetExceeded):
        call("c", fake=True)
    assert llm.read_trace()[-1]["status"] == "blocked_by_budget"


def test_missing_key_fails_before_any_network_use(monkeypatch):
    monkeypatch.setattr(llm, "_post", lambda *a, **k: pytest.fail("should not reach the network"))
    with pytest.raises(llm.ModelError, match="OPENROUTER_API_KEY"):
        call(fake=False)


def fake_openrouter(cost):
    def _post(key, body):
        usage = {"prompt_tokens": 100, "completion_tokens": 50}
        if cost is not None:
            usage["cost"] = cost
        return {"id": "gen-123", "choices": [{"message": {"content": "translated"}}], "usage": usage}
    return _post


def test_real_call_records_openrouter_cost_and_never_the_key(monkeypatch):
    secret = "sk-or-TEST-SECRET-VALUE"
    monkeypatch.setenv("OPENROUTER_API_KEY", secret)
    monkeypatch.setattr(llm, "model_prices", lambda model: (1e-6, 2e-6))
    monkeypatch.setattr(llm, "_post", fake_openrouter(cost=0.0042))

    result = call(fake=False)
    assert result["text"] == "translated" and result["cost_usd"] == 0.0042

    entry = llm.read_trace()[-1]
    assert entry["cost_source"] == "openrouter" and entry["generation_id"] == "gen-123"
    assert llm.spent() == pytest.approx(0.0042)
    for path in (llm.TRACE_PATH, *llm.CACHE_DIR.iterdir()):
        assert secret not in path.read_text(), f"key leaked into {path.name}"


def test_cost_falls_back_to_list_prices_and_says_so(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-x")
    monkeypatch.setattr(llm, "model_prices", lambda model: (1e-6, 2e-6))
    monkeypatch.setattr(llm, "_post", fake_openrouter(cost=None))
    result = call(fake=False)
    assert result["cost_usd"] == pytest.approx(100 * 1e-6 + 50 * 2e-6)
    assert llm.read_trace()[-1]["cost_source"] == "estimated_from_list_prices"


def test_key_read_from_env_file(tmp_path):
    (tmp_path / ".env").write_text('OPENROUTER_API_KEY="sk-or-from-file"\n')
    assert llm.load_key() == "sk-or-from-file"
