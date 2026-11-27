import numpy as np, pandas as pd, pytest
from cre import stats as S
from cre.risk import RiskLimits, drawdown_throttle, exposure_cap, CAPITALS_NOK, apply_risk
from cre.backtest import BacktestConfig, run_backtest
from conftest import make_ohlcv


def test_basic_metrics():
    idx = pd.date_range("2020-01-01", periods=5, freq="1D", tz="UTC")
    eq = pd.Series([100, 110, 99, 120, 90.0], idx)
    mdd, dur = S.max_drawdown(eq)
    assert mdd == pytest.approx(0.25) and dur >= 1
    r = np.array([0.01, -0.01, 0.02, 0.0])
    assert S.sharpe(r, 365) == pytest.approx(r.mean() / r.std(ddof=1) * np.sqrt(365))
    assert S.sortino(r, 365) > S.sharpe(r, 365)


def test_psr_dsr():
    rng = np.random.default_rng(0)
    r = rng.normal(0.001, 0.01, 1500)
    d1 = S.deflated_sharpe(r, 1); d100 = S.deflated_sharpe(r, 100, sr_var=0.001)
    assert d1["dsr"] == pytest.approx(d1["psr0"])
    assert d100["dsr"] < d1["dsr"] and 0 <= d100["dsr"] <= 1
    assert S.expected_max_sharpe(1000, 0.01) > S.expected_max_sharpe(10, 0.01) > 0
    noise = rng.normal(0, 0.01, 1500)
    assert S.deflated_sharpe(noise, 1)["psr0"] < 0.99


def test_bootstrap_deterministic_and_covers():
    rng = np.random.default_rng(1)
    r = rng.normal(0.002, 0.02, 1000)
    ref = np.random.default_rng(9).normal(0.0005, 0.02, 1000)
    a = S.block_bootstrap_ci(r, 365, 300, 10, seed=5, r_ref=ref)
    b = S.block_bootstrap_ci(r, 365, 300, 10, seed=5, r_ref=ref)
    assert a == b
    lo, hi = a["sharpe"]
    assert lo < S.sharpe(r, 365) < hi
    assert a["sharpe_diff_vs_ref"][0] < a["sharpe_diff_vs_ref"][1]


def test_vol_matched_weight():
    rng = np.random.default_rng(2)
    rb = rng.normal(0, 0.04, 2000); rs = rng.normal(0, 0.02, 2000)
    assert S.vol_matched_weight(rs, rb) == pytest.approx(0.5, abs=0.05)
    assert S.vol_matched_weight(rb, rb * 0.5) == 1.0   # capped, no leverage


def test_summarize_runs(df, fx):
    pos = (df.close > df.close.rolling(30).mean()).astype(float)
    res = run_backtest(df, pos, BacktestConfig(), fx=fx, start="2018-01-01", end="2020-12-31")
    m = S.summarize(res)
    for k in ["net_cagr", "sharpe", "sortino", "calmar", "max_drawdown", "profit_factor", "expectancy_nok", "win_rate",
              "exposure", "turnover_per_year", "trades_per_year", "latent_tax_nok"]:
        assert k in m
    assert 0 < m["exposure"] < 1 and m["n_round_trips"] > 3


# ---- risk ------------------------------------------------------------------------------------------------
def crash_series(n=400, seed=0, gap=False):
    idx = pd.date_range("2020-01-01", periods=n, freq="1D", tz="UTC")
    r = np.full(n, 0.0); r[100:140] = -0.02          # gradual ~ -55% crash (the throttle de-risks along the way)
    if gap:
        r[:] = 0.0; r[100] = -0.40                   # gap move: cannot be de-risked in time -> kill switch
    return pd.Series(1000 * np.cumprod(1 + r), idx)


def test_drawdown_throttle_levels_and_kill():
    close = crash_series()
    out = drawdown_throttle(pd.Series(1.0, index=close.index), close, RiskLimits())
    assert out.scale.iloc[:100].eq(1.0).all()
    assert sorted(set(out.scale.round(2))) == [0.25, 0.5, 1.0]        # gradual crash: de-risks, never reaches kill
    g = crash_series(gap=True)
    k = drawdown_throttle(pd.Series(1.0, index=g.index), g, RiskLimits())
    assert k.killed.iloc[-1] and k.position.iloc[-1] == 0.0 and k.drawdown.max() >= 0.30   # permanent kill
    # limits are configurable: 5/10/15 kill earlier on the gradual path
    tight = drawdown_throttle(pd.Series(1.0, index=close.index), close, RiskLimits(dd_limits=(.05, .10, .15)))
    assert tight.killed.any() and not out.killed.any()


def test_throttle_reduces_drawdown_and_is_causal():
    close = crash_series()
    pos = pd.Series(1.0, index=close.index)
    th = apply_risk(pos, close)
    ret = close.pct_change().fillna(0)
    dd = lambda p: (1 - (1 + p.shift(1).fillna(0) * ret).cumprod() / (1 + p.shift(1).fillna(0) * ret).cumprod().cummax()).max()
    assert dd(th) < dd(pos)
    # causality: truncating the future does not change the past overlay
    th2 = apply_risk(pos.iloc[:200], close.iloc[:200])
    assert np.allclose(th.iloc[:200].values, th2.values)


def test_kill_rearm_and_exposure_caps():
    close = crash_series()
    g = crash_series(gap=True)
    out = drawdown_throttle(pd.Series(1.0, index=g.index), g, RiskLimits(kill_cooldown_bars=30))
    assert out.killed.sum() > 0 and out.position.iloc[-1] > 0            # re-armed after cooldown
    assert exposure_cap(pd.Series([0.2, 0.9, 1.5]), RiskLimits(max_exposure=0.5)).tolist() == [0.2, 0.5, 0.5]
    for cap in CAPITALS_NOK:
        lim = RiskLimits(capital_nok=cap, max_position_nok=cap * 0.4)
        assert exposure_cap(pd.Series([1.0]), lim).iloc[0] == pytest.approx(0.4)
    bar = drawdown_throttle(pd.Series(1.0, index=close.index), close, RiskLimits(dd_limits=(.9, .95, .99), max_bar_loss=0.015))
    assert bar.killed.any()
