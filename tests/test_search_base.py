import json

import numpy as np
import pandas as pd
import pytest

from cre.registry import Registry
from cre.splits import TestToken
from cre.search import base as B
from search_helpers import LookAheadFamily, NoiseFamily, TrendFamily, make_data


def test_decision_rule_in_prereg_and_costs():
    r = B.load_decision_rule()
    assert r["search_end"] == "2023-12-31" and r["test_start"] == "2024-01-01"
    assert len(r["families"]) == 10 and set(r["families"]) == set(B.FAMILY_NAMES)
    assert B.cost_per_side("firi") == pytest.approx(r["cost_per_side"]) == pytest.approx(0.009)
    assert r["dsr_threshold"] == 0.95 and r["pbo_max"] == 0.5 and r["pbo_partitions"] == 16 and r["max_finalists"] == 3


def test_prereg_sha_recorded_at_first_sight(tmp_path):
    reg = Registry(tmp_path / "r.jsonl")
    s1 = B.master_prereg_status(reg)
    assert s1["sha256"] == B.sha256_file(B.MASTER_PREREG) and not s1["modified_since_first"]
    # a changed prereg is flagged as amendment
    p = tmp_path / "MASTER_search.md"; p.write_text(B.MASTER_PREREG.read_text() + "\nx")
    assert B.master_prereg_status(reg, p)["modified_since_first"]
    # the real registry carries the sha of the real prereg, written before any code
    real = Registry()
    assert real.first_prereg_sha("MASTER_search") is not None


def test_searchdata_hard_truncation():
    raw = make_data(end="2025-06-30")
    d = B.SearchData(raw)                                    # constructor truncates
    assert d.close.index.max() == pd.Timestamp("2023-12-31", tz="UTC")
    d.assert_clean()
    with pytest.raises(B.SearchDisciplineError):
        B.SearchData(raw, end=pd.Timestamp("2024-03-01", tz="UTC"))
    with pytest.raises(B.SearchDisciplineError):
        B.SearchData(raw, phase="test")                      # no token
    with pytest.raises(B.SearchDisciplineError):
        B.SearchData(raw, phase="test", token=object())
    x = d.add_extra("macro", pd.Series(1.0, index=pd.date_range("2020-01-01", "2025-01-01", tz="UTC")))
    assert x.index.max() <= pd.Timestamp("2023-12-31", tz="UTC")
    d.extra["leak"] = pd.Series(1.0, index=pd.date_range("2023-06-01", "2024-02-01", tz="UTC"))
    with pytest.raises(B.SearchDisciplineError):
        d.assert_clean()
    with pytest.raises(B.SearchDisciplineError):
        d.universe_at("2024-02-01")
    with pytest.raises(B.SearchDisciplineError):
        d.universe_at("2020-02-01", lag_days=0)
    short = B.SearchData(make_data()).with_end("2021-06-30")
    assert short.close.index.max() == pd.Timestamp("2021-06-30", tz="UTC")
    with pytest.raises(B.SearchDisciplineError):
        short.with_end("2022-01-01")


def test_test_phase_data_needs_registry_lock(tmp_path):
    reg = Registry(tmp_path / "r.jsonl")
    tok = reg.acquire_test_lock("x")
    d = B.SearchData(make_data(end="2025-06-30"), phase="test", token=tok)
    assert d.close.index.max() == pd.Timestamp("2025-06-30", tz="UTC")


def test_trialset_cost_recompute_and_shapes():
    cal = B.search_calendar()
    rng = np.random.default_rng(0)
    T = len(cal)
    w = (rng.random((T, 5)) > 0.5).astype(float)
    r = pd.Series(rng.normal(0, 0.03, T), cal)
    ts = B.TrialSet.from_weights("trend", r, w, [dict(k=i) for i in range(5)])
    c = 0.009
    tov = np.abs(np.diff(w, axis=0, prepend=0.0))
    np.testing.assert_allclose(ts.returns.to_numpy(), w * r.to_numpy()[:, None] - tov * c, atol=1e-12)
    np.testing.assert_allclose(ts.turnover.to_numpy(), tov, atol=1e-6)
    np.testing.assert_allclose(ts.gross().to_numpy(), w * r.to_numpy()[:, None], atol=1e-6)
    np.testing.assert_allclose(ts.recost(2.0).to_numpy(), w * r.to_numpy()[:, None] - tov * 2 * c, atol=1e-6)
    assert list(ts.meta.columns[:3]) == ["family", "param_hash", "p_k"] and ts.meta.index.is_unique
    assert ts.returns.index.equals(cal) and ts.n == 5


def test_from_weights_crops_warmup_and_enters_from_cash():
    idx = pd.date_range("2017-06-01", "2023-12-31", tz="UTC")
    r = pd.Series(0.001, index=idx)
    w = np.ones((len(idx), 1))
    ts = B.TrialSet.from_weights("trend", r, w, [dict(a=1)])
    assert ts.returns.index[0] == B.ANALYSIS_START
    assert ts.returns.iloc[0, 0] == pytest.approx(0.001 - 0.009)    # entering from cash on the first window day pays the cost
    assert ts.returns.iloc[1, 0] == pytest.approx(0.001)


def test_nan_filled_failures_stay_in_matrix():
    cal = B.search_calendar(); T = len(cal)
    g = np.full((T, 3), 0.001); g[:, 1] = np.nan; g[100:110, 2] = np.nan
    ts = B.TrialSet.from_gross("trend", g, np.zeros_like(g), np.ones_like(g), [dict(i=i) for i in range(3)], cal)
    assert ts.n == 3 and ts.meta["failed"].tolist() == [False, True, False]
    assert ts.meta["n_nan_filled"].tolist() == [0, T, 10]
    assert np.isfinite(ts.returns.to_numpy()).all()


def test_matrix_beyond_search_end_rejected():
    idx = pd.date_range("2018-01-01", "2024-02-01", tz="UTC")
    with pytest.raises(B.SearchDisciplineError):
        B.TrialSet.from_gross("trend", np.zeros((len(idx), 1)), np.zeros((len(idx), 1)), np.zeros((len(idx), 1)), [dict(a=1)], idx)
    with pytest.raises(ValueError):
        B.TrialSet.from_gross("trend", np.zeros((3, 1)), np.zeros((3, 1)), np.zeros((3, 1)), [], pd.date_range("2018-01-01", periods=3, tz="UTC"))


def test_store_roundtrip_registry_and_amendment_accounting(tmp_path):
    reg = Registry(tmp_path / "r.jsonl")
    data = B.SearchData(make_data())
    fam = NoiseFamily(n=40)
    ts = fam.generate(data)
    info = B.save_trialset(ts, tmp_path / "s", reg)
    assert info["n"] == 40 and info["n_ever"] == 40 and info["n_dropped_vs_previous"] == 0
    assert (tmp_path / "s" / "calendar_flow.parquet").exists()
    back = B.load_trialset("calendar_flow", tmp_path / "s")
    pd.testing.assert_frame_equal(back.returns, ts.returns, check_freq=False)
    assert B.search_n_trials(reg, "calendar_flow") == 40 == B.search_n_trials(reg)
    # amendment: a changed grid. the old param hashes stay in the append-only 'ever' file
    fam2 = NoiseFamily(n=40)
    ts2 = fam2.generate(data)
    ts2.meta["param_hash"] = [f"new{i}" for i in range(40)]
    info2 = B.save_trialset(ts2, tmp_path / "s", reg)
    assert info2["n"] == 40 and info2["n_ever"] == 80 and info2["n_dropped_vs_previous"] == 40
    assert len(B.read_ever(tmp_path / "s", "calendar_flow")) == 80
    # tampered matrix is detected
    pd.DataFrame(np.zeros_like(ts.returns.to_numpy()), index=ts.returns.index, columns=ts.returns.columns).to_parquet(tmp_path / "s" / "calendar_flow.parquet")
    with pytest.raises(B.SearchDisciplineError):
        B.load_trialset("calendar_flow", tmp_path / "s")


def test_assert_causal_accepts_causal_and_rejects_lookahead():
    data = B.SearchData(make_data())
    B.assert_causal(TrendFamily(), data, cuts=("2021-06-30", "2019-03-01"))
    with pytest.raises(B.SearchDisciplineError):
        B.assert_causal(LookAheadFamily(), data, cuts=("2021-06-30",))


def test_seeds_deterministic():
    f = NoiseFamily(n=5)
    d = B.SearchData(make_data())
    a, b = f.generate(d), f.generate(d)
    pd.testing.assert_frame_equal(a.returns, b.returns)
    assert B.stable_seed(1, "a") == B.stable_seed(1, "a") != B.stable_seed(1, "b")
    assert len(B.grid(a=[1, 2], b=[3, 4, 5])) == 6
