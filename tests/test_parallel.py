"""Running sets in parallel must not break the budget, the order or resume. No model calls."""

import csv
import threading

import pytest

from harness import batch, llm


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "TRACE_PATH", tmp_path / "trace.jsonl")
    monkeypatch.setattr(llm, "_reserved", {True: 0.0, False: 0.0})


def test_calls_in_flight_count_against_the_limit(ledger, monkeypatch):
    monkeypatch.setattr(llm, "SAFETY_LIMIT_USD", 0.0035)
    for _ in range(3):
        llm._reserve(0.001, fake=False)  # three calls in flight, nothing spent yet
    with pytest.raises(llm.BudgetExceeded, match="in flight"):
        llm._reserve(0.001, fake=False)


def test_parallel_reservations_never_pass_the_limit(ledger, monkeypatch):
    monkeypatch.setattr(llm, "SAFETY_LIMIT_USD", 0.0105)
    allowed, start = [], threading.Barrier(20)

    def worker():
        start.wait()  # all 20 ask at the same moment
        try:
            llm._reserve(0.001, fake=False)
            allowed.append(1)
        except llm.BudgetExceeded:
            pass
    threads = [threading.Thread(target=worker) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(allowed) == 10


def test_released_reservation_frees_the_budget(ledger, monkeypatch):
    monkeypatch.setattr(llm, "SAFETY_LIMIT_USD", 0.0015)
    llm._reserve(0.001, fake=False)
    llm._release(0.001, fake=False)
    llm._reserve(0.001, fake=False)  # does not raise


@pytest.fixture
def manifest(tmp_path, monkeypatch):
    path = tmp_path / "manifest.csv"
    rows = [("a-senior", "senior", ""), ("a-junior", "junior", ""), ("b-junior", "junior", "done"),
            ("b-senior", "senior", "")]
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "level", "status", "kind", "scope"])
        w.writerows([(i, lv, st, "problem_set", "in_scope") for i, lv, st in rows])
    monkeypatch.setattr(batch, "MANIFEST_PATH", path)
    monkeypatch.setattr(batch.llm, "summary", lambda: {"spent_usd": 0.0})
    monkeypatch.chdir(tmp_path)


def test_juniors_run_before_seniors_and_done_sets_are_skipped(manifest, monkeypatch):
    order = []
    monkeypatch.setattr(batch, "run_set", lambda s, fake=None, output_root=None: order.append(s) or {"set_id": s, "status": "done"})
    results = batch.run_sets(["a-senior", "a-junior", "b-junior", "b-senior"], workers=4)
    assert order[0] == "a-junior" and set(order[1:]) == {"a-senior", "b-senior"}
    assert {"set_id": "b-junior", "status": "skipped (already done)"} in results


def test_budget_stop_ends_the_batch(manifest, monkeypatch):
    def run(s, fake=None, output_root=None):
        raise llm.BudgetExceeded("limit")
    monkeypatch.setattr(batch, "run_set", run)
    results = batch.run_sets(["a-junior", "a-senior", "b-senior"], workers=1)
    statuses = {r["set_id"]: r["status"] for r in results}
    assert statuses["a-junior"] == "stopped by budget"
    assert statuses["a-senior"] == statuses["b-senior"] == "not started (budget stop)"


def test_one_failing_set_does_not_stop_the_others(manifest, monkeypatch):
    def run(s, fake=None, output_root=None):
        if s == "a-junior":
            raise ValueError("bad source")
        return {"set_id": s, "status": "done"}
    monkeypatch.setattr(batch, "run_set", run)
    statuses = {r["set_id"]: r["status"] for r in batch.run_sets(["a-junior", "a-senior"], workers=2)}
    assert statuses == {"a-junior": "error", "a-senior": "done"}
