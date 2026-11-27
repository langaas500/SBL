"""h07 DESCRIPTIVE sensitivity + cointegration diagnostics (TRAIN + VALIDATION data only; TEST untouched; never used for selection).
Run: python3 experiments/results/h07_sensitivity.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import numpy as np, pandas as pd
from cre.data import load_ohlcv, fx_series
from cre.backtest import BacktestConfig, run_backtest
from cre.costs import get_preset
from cre.tax import TaxConfig
from cre.splits import SPLITS, visible_until
from cre.stats import summarize
from cre.hypotheses import expand_grid
from cre.hypotheses import h07_stat_arb_rotation as M
from cre.risk import RiskLimits, apply_risk

H = M.HYPOTHESIS; grid = expand_grid(H.param_grid)
CHOSEN = {"k": 1, "mode": "coint", "n": 60}
TAX = TaxConfig(method="FIFO", loss_mode="carry_forward", rate=0.22)
btc_full = load_ohlcv("BTC", "1d")
data = {a: load_ohlcv(a, "1d") for a in H.assets}


def run(df, fx, pos, split, **kw):
    lo, hi = SPLITS.bounds(split)
    return summarize(run_backtest(df, pos, BacktestConfig(**kw), fx=fx, start=lo, end=hi))


def adf_t(x, lags=1):
    x = np.asarray(x, float); dx = np.diff(x)
    y = dx[lags:]; cols = [x[lags:-1], np.ones(len(y))] + [dx[lags - j - 1:len(dx) - j - 1] for j in range(lags)]
    X = np.column_stack(cols); b, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ b; s2 = e @ e / (len(y) - X.shape[1]); cov = s2 * np.linalg.inv(X.T @ X)
    return b[0] / np.sqrt(cov[0, 0])


def ar1_hl(x):
    x = np.asarray(x, float); phi = np.polyfit(x[:-1], x[1:], 1)[0]
    return (-np.log(2) / np.log(phi)) if 0 < phi < 1 else np.nan


def eg(la, lb):
    b, a = np.polyfit(lb, la, 1); res = la - (a + b * lb)
    return b, adf_t(res), ar1_hl(res), ar1_hl(la - lb)


L = []
# ---------------- diagnostics
L.append("## Cointegration / half-life diagnostics (descriptive; EG 5% critical value -3.34 ASSUMED, 2-variable MacKinnon-style)\n")
L.append("| pair | window | beta | EG ADF t | resid half-life (d) | ln-ratio half-life (d) |")
L.append("|---|---|---|---|---|---|")
roll_lines = []
for a, d in data.items():
    for split in ("train", "validation"):
        v = visible_until(d, split, SPLITS); lo, hi = SPLITS.bounds(split)
        v = v[((v.index >= lo) if lo is not None else True) & ((v.index <= hi) if hi is not None else True)]
        la = np.log(v["close"]); lb = np.log(btc_full["close"].reindex(v.index))
        if len(v) < 120:
            continue
        b, t, hl, hlr = eg(la.values, lb.values)
        L.append(f"| {a}/BTC | {split} ({len(v)} d) | {b:.2f} | {t:.2f} | {hl:.0f} | {hlr:.0f} |")
    # rolling 365d windows stepped 90d over train+validation data
    v = visible_until(d, "validation", SPLITS)
    la = np.log(v["close"]).values; lb = np.log(btc_full["close"].reindex(v.index)).values
    ts, hls, bs, hlrs = [], [], [], []
    for s in range(0, len(v) - 365, 90):
        b, t, hl, hlr = eg(la[s:s + 365], lb[s:s + 365]); ts.append(t); hls.append(hl); bs.append(b); hlrs.append(hlr)
    ts, hls, bs = map(np.array, (ts, hls, bs))
    roll_lines.append(f"| {a}/BTC | {len(ts)} | {np.mean(ts < -3.34):.2f} | {np.median(ts):.2f} | {np.nanmedian(hls):.0f} "
                      f"[{np.nanpercentile(hls, 10):.0f}, {np.nanpercentile(hls, 90):.0f}] | {np.mean(np.isnan(hls)):.2f} | "
                      f"{np.median(bs):.2f} [{np.min(bs):.2f}, {np.max(bs):.2f}] |")
L.append("\n### Rolling 365-day windows, step 90 d (train+validation data only)\n")
L.append("| pair | #windows | frac EG t < -3.34 | median EG t | median resid half-life [P10,P90] | frac no half-life (phi>=1 or <=0) | beta median [min,max] |")
L.append("|---|---|---|---|---|---|---|")
L += roll_lines

# ---------------- grid gross vs net
L.append("\n## Full grid: gross (zero cost, no tax) vs net (firi, tax), mean over ETH/SOL/XRP, capital 100k\n")
L.append("| split | scenario | median Sharpe | best Sharpe | #cfg Sharpe>0 | median net CAGR | best net CAGR | median B&H CAGR |")
L.append("|---|---|---|---|---|---|---|---|")
scen = {"gross": dict(cost=get_preset("zero"), tax=TaxConfig(enabled=False)),
        "firi, tax": dict(cost=get_preset("firi"), tax=TAX),
        "kraken_base, tax": dict(cost=get_preset("kraken_base"), tax=TAX),
        "kraken_10k, tax": dict(cost=get_preset("kraken_10k"), tax=TAX)}
vis_cache = {}
for split in ("train", "validation"):
    vis = {a: visible_until(d, split, SPLITS) for a, d in data.items()}
    fxs = {a: fx_series(v.index) for a, v in vis.items()}
    vis_cache[split] = (vis, fxs)
    poss = {(a, i): M.signal(vis[a], p) for a in vis for i, p in enumerate(grid)}
    bh = np.mean([run(vis[a], fxs[a], pd.Series(1.0, index=vis[a].index), split, cost=get_preset("firi"), tax=TAX)["net_cagr"] for a in vis])
    for sn, kw in scen.items():
        sh, cg = [], []
        for i, p in enumerate(grid):
            ms = [run(vis[a], fxs[a], poss[(a, i)], split, capital_nok=100000, **kw) for a in vis]
            sh.append(np.mean([x["sharpe"] for x in ms])); cg.append(np.mean([x["net_cagr"] for x in ms]))
        L.append(f"| {split} | {sn} | {np.median(sh):.2f} | {np.max(sh):.2f} | {int(np.sum(np.array(sh) > 0))}/{len(grid)} | "
                 f"{np.median(cg):.3f} | {np.max(cg):.3f} | {bh:.3f} |")

# ---------------- chosen config: capital x overlay
L.append(f"\n## Runner-chosen config {CHOSEN}: capital x drawdown-throttle (firi, market, tax)\n")
L.append("Overlay X% = drawdown throttle with limits (X/3, 2X/3, X), scales 0.5/0.25/0 (kill at X), 30-bar cooldown re-arm.\n")
L.append("| split | capital NOK | overlay | mean net CAGR | mean Sharpe | mean maxDD | mean round trips |")
L.append("|---|---|---|---|---|---|---|")
for split in ("train", "validation"):
    vis, fxs = vis_cache[split]
    for cap in (10000, 50000, 100000):
        for ov in ("none", "10%", "20%", "30%"):
            ms = []
            for a in vis:
                pos = M.signal(vis[a], CHOSEN)
                if ov != "none":
                    lim = float(ov[:-1]) / 100
                    pos = apply_risk(pos, vis[a]["close"], RiskLimits(capital_nok=cap, kill_cooldown_bars=30, dd_limits=(lim / 3, 2 * lim / 3, lim)))
                ms.append(run(vis[a], fxs[a], pos, split, capital_nok=cap, cost=get_preset("firi"), tax=TAX))
            L.append(f"| {split} | {cap} | {ov} | {np.mean([x['net_cagr'] for x in ms]):.3f} | {np.mean([x['sharpe'] for x in ms]):.2f} | "
                     f"{np.mean([x['max_drawdown'] for x in ms]):.3f} | {np.mean([x['n_round_trips'] for x in ms]):.1f} |")

# ---------------- descriptive alt-or-BTC rotation, pre-tax, cost on turnover
L.append("\n## DESCRIPTIVE pre-tax 'alt-or-BTC' rotation (chosen config; hold alt when long, else BTC) vs BTC buy-and-hold\n")
L.append("Daily close-to-close returns, signal lagged one bar, cost = 0.80% per leg (ASSUMED all-in Firi-like one-way), a full alt<->BTC switch pays two legs (1.60%); no tax, no volume cap. Optimistic.\n")
L.append("| pair | split | rotation CAGR | BTC B&H CAGR | alt B&H CAGR | rotation Sharpe | BTC Sharpe | switches |")
L.append("|---|---|---|---|---|---|---|---|")
for split in ("train", "validation"):
    for a in H.assets:
        v = visible_until(data[a], split, SPLITS); lo, hi = SPLITS.bounds(split)
        w = M.signal(v, CHOSEN).shift(1).fillna(0.0)
        ra = v["close"].pct_change(); rb = btc_full["close"].reindex(v.index).pct_change()
        cost = 0.0080 * w.diff().abs().fillna(0.0) * 2          # switch = sell one asset + buy other (0.80% per leg round-ish ASSUMED)
        r = (w * ra + (1 - w) * rb - cost)[lambda s: ((s.index >= lo) if lo is not None else True) & ((s.index <= hi) if hi is not None else True)].dropna()
        rbb = rb[r.index]; raa = ra[r.index]
        cg = lambda x: (1 + x).prod() ** (365 / len(x)) - 1
        sh = lambda x: x.mean() / x.std() * np.sqrt(365)
        L.append(f"| {a}/BTC | {split} | {cg(r):.3f} | {cg(rbb):.3f} | {cg(raa):.3f} | {sh(r):.2f} | {sh(rbb):.2f} | {int(w.diff().abs().sum())} |")
out = "\n".join(L)
print(out)
Path(__file__).with_name("h07_sensitivity.md").write_text("# h07 descriptive sensitivity + diagnostics (TRAIN+VALIDATION only; not used for selection)\n\n" + out + "\n")
