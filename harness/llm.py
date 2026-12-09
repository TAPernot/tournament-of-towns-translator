"""Every model call goes through call_model().

It provides, in one place:
  - the API key, read from the environment or .env and never written anywhere
  - a budget guard: before each call, recorded spend + this call's worst case
    must stay under the safety limit (default $4 of the $5 cap)
  - a response cache: identical requests are answered from disk at no cost
  - a run trace: one JSON line per call in logs/run_trace.jsonl
  - a fake mode (TOT_FAKE_LLM=1 or fake=True) that exercises all of the above
    without touching the network or the key

Spend is the cost OpenRouter reports for each call (usage accounting), so the
trace can be reconciled with the OpenRouter dashboard.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from pathlib import Path

import requests

from harness.fetch import fetch

CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"
MODELS_URL = "https://openrouter.ai/api/v1/models"   # public price list, no key needed
KEY_URL = "https://openrouter.ai/api/v1/key"         # remaining credit on the key

HARD_CAP_USD = 5.00
SAFETY_LIMIT_USD = float(os.getenv("TOT_BUDGET_LIMIT", "4.00"))
TRACE_PATH = Path("logs/run_trace.jsonl")
CACHE_DIR = Path("cache/llm")
ENV_PATH = Path(".env")
APP_TITLE = "ToT archive agent"

FAKE_COST_USD = 0.001  # pretend cost per fake call, so the budget guard can be tested

# Sets can run in parallel threads (run.py run --workers N). One lock guards the trace
# file and the budget. Each call reserves its worst-case cost before it starts and
# releases it when its real cost is in the trace, so N calls in flight can't each pass
# the check and together go over the limit.
_LOCK = threading.RLock()
_reserved = {True: 0.0, False: 0.0}  # by fake / real


class BudgetExceeded(RuntimeError):
    pass


class ModelError(RuntimeError):
    pass


# ── Key handling ─────────────────────────────────────────────────────────────

def load_key() -> str:
    """Read the key from the environment or .env. Never print or log it."""
    key = os.getenv("OPENROUTER_API_KEY")
    if not key and ENV_PATH.exists():
        for line in ENV_PATH.read_text().splitlines():
            if line.strip().startswith("OPENROUTER_API_KEY="):
                key = line.split("=", 1)[1].strip().strip("'\"")
    if not key:
        raise ModelError("OPENROUTER_API_KEY is not set (add it to .env, see .env.example)")
    return key


def key_status() -> dict:
    """Ask OpenRouter how much of the key's limit is used. Costs nothing."""
    response = requests.get(KEY_URL, headers={"Authorization": f"Bearer {load_key()}"}, timeout=30)
    response.raise_for_status()
    data = response.json().get("data", {})
    return {k: data.get(k) for k in ("label", "usage", "limit", "limit_remaining")}


# ── Trace and spend ──────────────────────────────────────────────────────────

def _trace(entry: dict) -> None:
    TRACE_PATH.parent.mkdir(parents=True, exist_ok=True)
    entry = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **entry}
    with _LOCK, TRACE_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def read_trace() -> list[dict]:
    with _LOCK:
        if not TRACE_PATH.exists():
            return []
        text = TRACE_PATH.read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def spent(fake: bool = False) -> float:
    """Total paid for so far. Fake and real spend are kept apart."""
    return sum(e.get("cost_usd") or 0.0 for e in read_trace()
               if e.get("fake", False) == fake and not e.get("cached") and e.get("status") == "ok")


def summary() -> dict:
    real = [e for e in read_trace() if not e.get("fake")]
    paid = [e for e in real if e.get("status") == "ok" and not e.get("cached")]
    return {
        "paid_calls": len(paid),
        "cached_calls": sum(1 for e in real if e.get("cached")),
        "spent_usd": round(spent(), 6),
        "models": sorted({e["model"] for e in paid}),
        "safety_limit_usd": SAFETY_LIMIT_USD,
        "hard_cap_usd": HARD_CAP_USD,
    }


# ── Prices and the budget guard ──────────────────────────────────────────────

def model_prices(model: str) -> tuple[float, float]:
    """(USD per input token, USD per output token) from OpenRouter's public list.

    The list is cached in cache/; delete cache/ to refresh prices.
    """
    for entry in json.loads(fetch(MODELS_URL))["data"]:
        if entry["id"] == model:
            return float(entry["pricing"]["prompt"]), float(entry["pricing"]["completion"])
    raise ModelError(f"model {model!r} not found in OpenRouter's model list")


def worst_case_cost(model: str, messages: list[dict], max_tokens: int) -> float:
    """Upper estimate: Russian text can be ~1 token per 2 characters."""
    chars, images = 0, 0
    for m in messages:
        parts = m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}]
        chars += sum(len(p.get("text", "")) for p in parts)
        images += sum(1 for p in parts if p.get("type") == "image_url")
    # An A4 page image is roughly 1,000-1,600 input tokens depending on the model; reserve 3,000.
    input_tokens = chars // 2 + 50 + images * 3000
    price_in, price_out = model_prices(model)
    return input_tokens * price_in + max_tokens * price_out


def check_budget(estimate: float, fake: bool) -> None:
    """Check spend + calls in flight + this call against the limit. Call with _LOCK held."""
    already, in_flight = spent(fake), _reserved[fake]
    if already + in_flight + estimate > SAFETY_LIMIT_USD:
        raise BudgetExceeded(
            f"stopping: spent ${already:.4f} + calls in flight up to ${in_flight:.4f} + this call up to "
            f"${estimate:.4f} would pass the ${SAFETY_LIMIT_USD:.2f} safety limit (hard cap ${HARD_CAP_USD:.2f})")


def _reserve(estimate: float, fake: bool) -> None:
    with _LOCK:
        check_budget(estimate, fake)
        _reserved[fake] += estimate


def _release(estimate: float, fake: bool) -> None:
    with _LOCK:
        _reserved[fake] = max(0.0, _reserved[fake] - estimate)


# ── The call ─────────────────────────────────────────────────────────────────

def _cache_key(model: str, messages: list[dict], max_tokens: int, temperature: float) -> str:
    payload = json.dumps([model, messages, max_tokens, temperature], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()


def _post(key: str, body: dict) -> dict:
    """POST with a couple of retries for rate limits and server errors."""
    headers = {"Authorization": f"Bearer {key}", "X-Title": APP_TITLE, "Content-Type": "application/json"}
    for attempt in range(3):
        response = requests.post(CHAT_URL, headers=headers, json=body, timeout=180)
        if response.status_code in (429, 500, 502, 503) and attempt < 2:
            time.sleep(5 * (attempt + 1))
            continue
        if response.status_code != 200:
            raise ModelError(f"OpenRouter returned {response.status_code}: {response.text[:300]}")
        return response.json()
    raise ModelError("OpenRouter kept failing after retries")


def call_model(
    messages: list[dict],
    *,
    model: str,
    set_id: str,
    step: str,
    prompt_version: str = "",
    max_tokens: int = 4000,
    temperature: float = 0.0,
    fake: bool | None = None,
    fake_response: str = '{"fake": true}',
) -> dict:
    """Send a chat request (or answer it from cache / fake mode) and record it."""
    if fake is None:
        fake = os.getenv("TOT_FAKE_LLM") == "1"
    key = _cache_key(model, messages, max_tokens, temperature)
    cache_file = CACHE_DIR / f"{'fake-' if fake else ''}{key}.json"
    base = {"set_id": set_id, "step": step, "model": model, "prompt_version": prompt_version,
            "fake": fake, "request_hash": key[:16]}

    if cache_file.exists():
        cached = json.loads(cache_file.read_text(encoding="utf-8"))
        _trace({**base, "status": "ok", "cached": True, "cost_usd": 0.0,
                "input_tokens": cached.get("input_tokens"), "output_tokens": cached.get("output_tokens")})
        return {**cached, "cached": True, "cost_usd": 0.0, "request_hash": key[:16]}

    started = time.time()
    estimate = 0.0
    try:
        if fake:
            estimate = FAKE_COST_USD
            _reserve(estimate, fake=True)
            result = {"text": fake_response, "input_tokens": 0, "output_tokens": 0,
                      "cost_usd": FAKE_COST_USD, "cost_source": "fake", "generation_id": None}
        else:
            api_key = load_key()  # fail fast, before any network use
            estimate = worst_case_cost(model, messages, max_tokens)
            _reserve(estimate, fake=False)
            data = _post(api_key, {
                "model": model, "messages": messages, "max_tokens": max_tokens,
                "temperature": temperature, "usage": {"include": True},
            })
            usage = data.get("usage") or {}
            cost = usage.get("cost")
            cost_source = "openrouter"
            if cost is None:  # fall back to list prices, and say so in the trace
                price_in, price_out = model_prices(model)
                cost = usage.get("prompt_tokens", 0) * price_in + usage.get("completion_tokens", 0) * price_out
                cost_source = "estimated_from_list_prices"
            choice = data["choices"][0]
            # Reasoning models can spend the whole allowance thinking and return no text
            # (deepseek-v4.1-flash, 9 Nov 2026: 4000 tokens, finish_reason "length").
            result = {"text": choice["message"].get("content") or "", "finish_reason": choice.get("finish_reason"),
                      "input_tokens": usage.get("prompt_tokens"), "output_tokens": usage.get("completion_tokens"),
                      "cost_usd": float(cost), "cost_source": cost_source, "generation_id": data.get("id")}
    except BudgetExceeded as exc:
        _trace({**base, "status": "blocked_by_budget", "cached": False, "cost_usd": 0.0, "error": str(exc)})
        raise
    except Exception as exc:
        with _LOCK:
            _release(estimate, fake)
            _trace({**base, "status": "error", "cached": False, "cost_usd": 0.0, "error": str(exc)[:300]})
        raise

    # Never cache an empty or cut-off reply, or a re-run would replay it.
    if result["text"].strip() and result.get("finish_reason") != "length":
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        tmp = cache_file.with_suffix(f".{threading.get_ident()}.tmp")  # write whole, then rename
        tmp.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, cache_file)
    with _LOCK:  # the real cost enters the trace and the reservation leaves in one step
        _release(estimate, fake)
        _trace({**base, "status": "ok", "cached": False, "duration_s": round(time.time() - started, 2),
                "finish_reason": result.get("finish_reason"), "empty_reply": not result["text"].strip(),
                **{k: result[k] for k in ("input_tokens", "output_tokens", "cost_usd", "cost_source",
                                          "generation_id")}})
    return {**result, "cached": False, "request_hash": key[:16]}
