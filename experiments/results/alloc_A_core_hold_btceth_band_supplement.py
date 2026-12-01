"""Supplement for alloc_A_core_hold_btceth_band (descriptive; pre-2024 rows ONLY; cannot rescue a failed primary).
Run: python3 experiments/results/alloc_A_core_hold_btceth_band_supplement.py
(1) kraken_base + firi validation of the hold (BTC, ETH, 50/50 proxy); (2) 50/50 BTC/ETH with 20% relative-band rebalance
(<=2x/yr) simulated with proportional costs and cre.tax ledger per asset; (3) vol-matched/cash blend check.
Every variant logged as an 'explore' trial in the registry.
"""
import json, sys
import numpy as np, pandas as pd
sys.path.insert(0, "/home/user/SBL")
from cre.data import load_ohlcv, fx_series, data_hash
from cre.backtest import BacktestConfig, run_backtest
from cre.costs import get_preset
from cre.tax import TaxConfig, TaxLedger
from cre import stats as S
from cre.registry import Registry
from cre.splits import SPLITS, visible_until

ID = "alloc_A_core_hold_btceth_band"; reg = Registry()
END = pd.Timestamp("2023-12-31 23:59:59", tz="UTC")
A = {a: visible_until(load_ohlcv(a, "1d"), "validation", SPLITS) for a in ("BTC", "ETH")}
assert max(d.index.max() for d in A.values()) <= END
FX = {a: fx_series(d.index) for a, d in A.items()}
out = {}

def hold(a, preset, lo, hi):
    df = A[a]; res = run_backtest(df, pd.Series(1.0, index=df.index), BacktestConfig(100000, get_preset(preset), TaxConfig()), fx=FX[a], start=lo, end=hi)
    return res, S.summarize(res)

def log(params, split, preset, m, asset=""):
    reg.log_run(ID, "explore", params, split, preset, {}, {k: (None if isinstance(v, float) and not np.isfinite(v) else v) for k, v in m.items()}, data_hash(A["BTC"]), asset=asset)

W = {"train_full": (pd.Timestamp("2017-11-01", tz="UTC"), pd.Timestamp("2021-12-31 23:59", tz="UTC")),
     "validation": (pd.Timestamp("2022-01-01", tz="UTC"), END)}
for wn, (lo, hi) in W.items():
    for preset in ("firi", "kraken_base"):
        rr = {}
        for a in A:
            res, m = hold(a, preset, lo, hi); rr[a] = (res, m)
            log({"variant": "hold_lump", "window": wn}, "train" if wn.startswith("train") else "validation", preset, m, a)
        mix = (rr["BTC"][0].equity_net + rr["ETH"][0].equity_net) / 2      # 50/50 no-rebalance proxy, both start at 100k
        eqm = mix; r = S.returns_from_equity(eqm); cg = S.cagr_from_equity(eqm); sh = S.sharpe(r, 365.25)
        out[f"{wn}|{preset}"] = dict(BTC_cagr=rr["BTC"][1]["net_cagr"], BTC_sharpe=rr["BTC"][1]["sharpe"], BTC_mdd=rr["BTC"][1]["max_drawdown"],
                                    ETH_cagr=rr["ETH"][1]["net_cagr"], mix5050_cagr=cg, mix5050_sharpe=sh, mix5050_mdd=S.max_drawdown(eqm)[0],
                                    mix_final_x=float(eqm.iloc[-1] / 100000))

def band_sim(preset, lo, hi, band=0.20, max_per_year=2, w0=0.5):
    """50/50 BTC/ETH in NOK (close prices x fx); rebalance to 50/50 when a weight drifts >band relative from target, <=max_per_year,
    cost = fee + (half-spread+slippage)+fx per side on traded notional; per-asset FIFO tax ledger, tax settled Jan of next year."""
    c = get_preset(preset); side = c.taker_fee + (c.half_spread_bps + c.slippage_bps + c.fx_bps) / 1e4
    px = pd.DataFrame({a: A[a].close * FX[a].reindex(A[a].index).ffill() for a in A}).loc[lo:hi].dropna()
    led = {a: TaxLedger(TaxConfig()) for a in A}; u = {}; cash = 100000.0
    for a in A:
        spend = cash * w0 / (1 + side); u[a] = spend / px[a].iloc[0]; led[a].buy(u[a], spend * (1 + side))
    cash = 0.0; ntr = 0; yr_cnt = {}; eq = []; paid = 0.0
    for i, (t, row) in enumerate(px.iterrows()):
        if i > 0 and t.year != px.index[i - 1].year:           # settle previous year's tax from the portfolio (sell pro rata)
            tax = sum(led[a].settle_year(t.year - 1) for a in A)
            if tax > 0:
                tot = sum(u[a] * row[a] for a in A)
                for a in A:
                    q = u[a] * row[a] / tot * tax / (1 - side) / row[a]; q = min(q, u[a])
                    led[a].sell(t.year, q, q * row[a] * (1 - side)); u[a] -= q
                paid += tax
        v = {a: u[a] * row[a] for a in A}; tot = sum(v.values())
        wts = {a: v[a] / tot for a in A}
        if max(abs(wts[a] / w0 - 1) for a in A) > band and yr_cnt.get(t.year, 0) < max_per_year:
            tgt = tot * w0
            for a in A:                                         # sells first
                if v[a] > tgt:
                    q = (v[a] - tgt) / row[a]; led[a].sell(t.year, q, q * row[a] * (1 - side)); u[a] -= q; cash += q * row[a] * (1 - side)
            for a in A:
                if v[a] < tgt:
                    spend = min(cash, tgt - v[a]) / (1 + side) if False else cash / (1 + side) if True else 0
                    q = spend / row[a]; led[a].buy(q, spend * (1 + side)); u[a] += q; cash = 0.0
            yr_cnt[t.year] = yr_cnt.get(t.year, 0) + 1; ntr += 1
        eq.append(sum(u[a] * row[a] for a in A) + cash)
    eq = pd.Series(eq, px.index); end_px = px.iloc[-1]
    liq = sum(u[a] * end_px[a] * (1 - side) for a in A)
    unreal = sum(led[a].latent_tax(px.index[-1].year, u[a] * end_px[a] * (1 - side)) for a in A)
    final = liq - unreal; yrs = (px.index[-1] - px.index[0]).days / 365.25
    eq_net = eq.copy(); eq_net.iloc[-1] = final
    return dict(final_x=final / 100000, cagr=(final / 100000) ** (1 / yrs) - 1, rebalances=ntr, tax_paid=paid,
                sharpe=S.sharpe(S.returns_from_equity(eq_net), 365.25), mdd=S.max_drawdown(eq_net)[0])

for wn, (lo, hi) in W.items():
    for preset in ("firi", "kraken_base"):
        for band in (None, 0.20):
            m = band_sim(preset, lo, hi, band=band if band else 9.0)
            out[f"{wn}|{preset}|band={band}"] = m
            log({"variant": f"mix5050_band_{band}", "window": wn}, "train" if wn.startswith("train") else "validation", preset,
                dict(net_cagr=m["cagr"], sharpe=m["sharpe"], max_drawdown=m["mdd"], final_net_nok=m["final_x"] * 1e5))

# vol-matched / cash blend (validation, kraken_base): hold at weight w vs cash
rb = S.returns_from_equity(hold("BTC", "kraken_base", *W["validation"])[0].equity_net)
out["validation|btc_blend_sharpe"] = {str(w): S.sharpe(w * rb, 365.25) for w in (0.25, 0.5, 1.0)}
print(json.dumps(out, indent=1, default=float))
json.dump(out, open("/home/user/SBL/experiments/results/alloc_A_core_hold_btceth_band_supplement.json", "w"), indent=1, default=float)
