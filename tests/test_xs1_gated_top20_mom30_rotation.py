"""Look-ahead / lag unit tests for xs1_gated_top20_mom30_rotation (synthetic data, no disk)."""
import numpy as np
import pandas as pd
import pytest

from cre.hypotheses import xs1_gated_top20_mom30_rotation as X


def _panel(n=400, m=12, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2020-01-01", periods=n, freq="D", tz="UTC")
    cols = [f"c{i}" for i in range(m)]
    close = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0.001, 0.04, (n, m)), axis=0)), index=idx, columns=cols)
    qvol = pd.DataFrame(5e6 * (1 + rng.random((n, m))), index=idx, columns=cols)
    ref = close * np.exp(rng.normal(0, 0.01, (n, m)))
    rank_lag = pd.DataFrame(np.tile(np.arange(1, m + 1), (n, 1)).astype(float), index=idx, columns=cols)
    btc = pd.Series(100 * np.exp(np.cumsum(rng.normal(0.002, 0.03, n))), index=idx)
    return close, qvol, ref, rank_lag, btc


def _build(p, phase=2, **kw):
    return X.build_rotation(*p, phase=phase, side_cost=0.009, **kw)


def test_truncation_invariance():
    p = _panel()
    full = _build(p)
    assert full["pos"].sum() > 0           # test is not vacuous
    for k in (150, 250, 333):
        part = _build(tuple(x.iloc[:k] for x in p))
        pd.testing.assert_series_equal(part["pos"], full["pos"].iloc[:k], check_names=False)
        np.testing.assert_allclose(part["close"].values, full["close"].values[:k], rtol=1e-12)


def test_future_perturbation_does_not_change_past():
    p = _panel()
    T = 260
    base = _build(p)
    q = [x.copy() for x in p]
    rng = np.random.default_rng(5)
    for j in (0, 1, 2, 4):                       # close, qvol, ref(cm price), btc
        q[j].iloc[T + 1:] = q[j].iloc[T + 1:] * (1 + rng.random(q[j].iloc[T + 1:].shape))
    q[3].iloc[T + 1:] = 1.0                      # also scramble lagged ranks in the future
    alt = _build(tuple(q))
    pd.testing.assert_series_equal(alt["pos"].iloc[:T + 1], base["pos"].iloc[:T + 1], check_names=False)
    np.testing.assert_allclose(alt["close"].values[:T + 1], base["close"].values[:T + 1], rtol=1e-12)


def test_entry_is_next_close_and_hold_seven_days():
    p = _panel()
    out = _build(p, phase=2)
    pos = out["pos"].values
    idx = out.index
    on = np.where(pos > 0)[0]
    assert len(on) > 0
    # first held block must start the day AFTER a phase-weekday decision day, i.e. pos starts at t+1 with weekday(t)==2
    starts = [i for i in on if pos[i - 1] == 0]
    for s in starts:
        assert idx[s - 1].dayofweek == 2
    # engine holds bar d+1 when pos[d]=1; blocks are multiples of 7
    blocks = np.diff(np.flatnonzero(np.diff(np.r_[0, pos, 0])))[::2]
    assert all(b % 7 == 0 for b in blocks)


def test_day_of_decision_price_move_is_not_used_for_the_same_day_fill():
    """A shock on day t+1 (the execution day) must not influence the pick made at close t."""
    p = _panel()
    base = _build(p, return_diag=True)[1]["picks"]
    q = [x.copy() for x in p]
    dec = [d for d, pk, f in base][5]
    i = list(p[0].index).index(dec)
    q[0].iloc[i + 1] = q[0].iloc[i + 1] * 3.0
    alt = _build(tuple(q), return_diag=True)[1]["picks"]
    assert [x for x in base if x[0] == dec] == [x for x in alt if x[0] == dec]


def test_rank_lag_is_applied_in_loader_panel():
    P = X.load_panel()
    uni = pd.read_parquet(X.WIDE / "universe" / "pit_top150_daily.parquet")
    uni["time"] = pd.to_datetime(uni["time"], utc=True)
    r = uni.pivot(index="time", columns="asset", values="rank_core")
    c = "eth"
    t = pd.Timestamp("2021-03-10", tz="UTC")
    assert P["rank_lag"].loc[t, c] == r.loc[t - pd.Timedelta(days=1), c]


def test_fewer_than_min_eligible_gives_cash():
    p = _panel(m=6)
    out = _build(p)
    assert out["pos"].sum() == 0
