import numpy as np, pandas as pd, pytest
from cre.hypotheses import h07_stat_arb_rotation as H, expand_grid
from cre.runner import assert_causal
from conftest import make_ohlcv


@pytest.fixture(scope="module")
def pair():
    btc = make_ohlcv(end="2019-12-31", seed=3, vol=0.03, drift=0.0)
    alt = make_ohlcv(end="2019-12-31", seed=4, vol=0.03, drift=0.0)
    return alt, btc


@pytest.fixture(autouse=True)
def partner(pair, monkeypatch):
    monkeypatch.setattr(H, "PARTNER_LOADER", lambda idx: pair[1]["close"])


@pytest.mark.parametrize("mode", ["ratio", "coint"])
@pytest.mark.parametrize("n,k", [(20, 1), (60, 2)])
def test_causal_and_bounds(pair, mode, n, k):
    alt, _ = pair
    p = {"mode": mode, "n": n, "k": k}
    s = H.signal(alt, p)
    assert s.index.equals(alt.index) and s.between(0, 1).all() and not s.isna().any() and s.sum() > 0
    assert_causal(H, alt, p)


@pytest.mark.parametrize("mode", ["ratio", "coint"])
def test_lookahead_future_shock_in_either_leg(pair, monkeypatch, mode):
    alt, btc = pair
    p = {"mode": mode, "n": 20, "k": 1}
    s0 = H.signal(alt, p); cut = 800
    cols = ["open", "high", "low", "close"]
    a2 = alt.copy(); a2.iloc[cut:, a2.columns.get_indexer(cols)] *= 0.05          # future crash of the alt
    pd.testing.assert_series_equal(s0.iloc[:cut], H.signal(a2, p).iloc[:cut])
    b2 = btc.copy(); b2.iloc[cut:, b2.columns.get_indexer(cols)] *= 20.0           # future spike of BTC
    monkeypatch.setattr(H, "PARTNER_LOADER", lambda idx: b2["close"])
    pd.testing.assert_series_equal(s0.iloc[:cut], H.signal(alt, p).iloc[:cut])
    # truncation of the alt frame (runner's visible_until) must not change earlier values even though the partner is full-length
    monkeypatch.setattr(H, "PARTNER_LOADER", lambda idx: btc["close"])
    for c in (300, 900):
        pd.testing.assert_series_equal(H.signal(alt.iloc[:c], p), s0.iloc[:c])


def test_buys_cheap_ratio_and_exits_at_mean():
    idx = pd.date_range("2020-01-01", periods=120, freq="D", tz="UTC")
    b = pd.Series(100.0 + np.sin(np.arange(120)) * 0.2, idx)
    a = b.copy() * 0.05
    a.iloc[60] *= 0.8                                      # alt drops 20% vs BTC for a day
    a.iloc[61:64] *= np.array([0.9, 0.97, 1.0])
    d = pd.DataFrame(dict(open=a, high=a, low=a, close=a, volume=1.0))
    H.PARTNER_LOADER = lambda i: b
    try:
        s = H.signal(d, {"mode": "ratio", "n": 20, "k": 2})
    finally:
        H.PARTNER_LOADER = H._default_partner
    assert s.iloc[59] == 0.0 and s.iloc[60] == 1.0 and s.iloc[-1] == 0.0


def test_missing_partner_means_flat(pair, monkeypatch):
    alt, btc = pair
    monkeypatch.setattr(H, "PARTNER_LOADER", lambda idx: btc["close"].iloc[:100])
    s = H.signal(alt, {"mode": "ratio", "n": 20, "k": 1})
    assert (s.iloc[200:] == 0.0).all()


def test_grid_size():
    assert len(expand_grid(H.HYPOTHESIS.param_grid)) == 12


def test_closed_form_matches_bruteforce(pair):
    alt, btc = pair
    la, lb = np.log(alt["close"]), np.log(btc["close"]); n = 20; L = 80; t = 500
    z, hl = H.spread_stats(la, lb, n, "coint")
    ya, xb = la.iloc[t - L + 1:t + 1].values, lb.iloc[t - L + 1:t + 1].values
    beta = np.cov(ya, xb)[0, 1] / np.var(xb, ddof=1)
    x = la.iloc[:t + 1] - beta * lb.iloc[:t + 1]
    w = x.iloc[-n:]
    assert z.iloc[t] == pytest.approx((x.iloc[-1] - w.mean()) / w.std(ddof=1), rel=1e-6)
    xs = x.iloc[-(L + 1):].values            # L (x_s, x_{s-1}) pairs, s in the trailing L-bar window
    phi = np.cov(xs[1:], xs[:-1])[0, 1] / np.var(xs[:-1], ddof=1)
    if 0 < phi < 1:
        assert hl.iloc[t] == pytest.approx(-np.log(2) / np.log(phi), rel=1e-4)
