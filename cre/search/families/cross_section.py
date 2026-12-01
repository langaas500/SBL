"""Search family `cross_section`: long-only top-k rotation over the point-in-time wide universe (incl. dead coins).

Pre-registered in experiments/prereg/search_cross_section.md (exact grids, definitions, rationale). 40 sorts x 25 pick sets x 3 rebalance
frequencies x 4 gates = 12,000 configurations; every one is a trial, nothing is dropped.

Timing: a decision at the close of day d uses rows <= d only; the weight held over day d+1 is that decision. Holdings drift between
refreshes (buy-and-hold); the stored turnover is the exact traded amount, gross = sum(held weights * same-day returns).
"""
from __future__ import annotations

import zlib
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np
import pandas as pd

from .. import base
from ..base import Family, SearchData, TrialSet

IDX_START = pd.Timestamp("2016-01-01", tz="UTC")       # warm-up start of the panels
GLITCH = 9.0                                            # daily return above +900% = price-base discontinuity -> 0
VOL_FLOOR = 1_000_000.0
FIRI = ("btc", "eth", "sol", "xrp", "ada", "ltc", "dot")
KRAKEN = (
    '1inch', 'aave', 'aca', 'ach', 'ada', 'adx', 'akt', 'alcx', 'algo', 'alice', 'alpha', 'ankr', 'ape', 'api3', 'apt', 'ar', 'arb',
    'astr', 'atlas', 'atom', 'auction', 'audio', 'ava', 'avax', 'axs', 'badger', 'bal', 'band', 'bat', 'bch', 'bico', 'blur', 'blz',
    'bnb', 'bnt', 'bonk', 'btc', 'c98', 'cake', 'celo', 'celr', 'cfx', 'chr', 'chz', 'comp', 'coq', 'coti', 'cro', 'crv', 'cspr',
    'ctc', 'ctsi', 'cvc', 'cvx', 'dash', 'dcr', 'dent', 'doge', 'dot', 'dydx', 'egld', 'enj', 'ens', 'etc', 'eth', 'ewt', 'fet',
    'fida', 'fil', 'floki', 'flr', 'flux', 'forth', 'fun', 'fxs', 'gala', 'gas', 'ghst', 'glmr', 'gmt', 'gmx', 'gno', 'grt', 'gtc',
    'hbar', 'hft', 'hnt', 'icp', 'idex', 'imx', 'inj', 'jasmy', 'joe', 'jst', 'jto', 'kas', 'kava', 'keep', 'knc', 'ksm', 'lcx',
    'ldo', 'link', 'lpt', 'lqty', 'lrc', 'lsk', 'ltc', 'luna', 'mana', 'mask', 'meme', 'metis', 'mina', 'mir', 'mln', 'mnt', 'movr',
    'multi', 'nano', 'near', 'neo', 'nexo', 'nmr', 'ocean', 'ogn', 'okb', 'omg', 'op', 'orca', 'osmo', 'oxt', 'pepe', 'perp', 'pha',
    'pols', 'powr', 'prime', 'pro', 'pyth', 'qnt', 'qtum', 'rad', 'rare', 'ray', 'ren', 'req', 'rlc', 'rpl', 'rsr', 'rune', 'samo',
    'sand', 'sc', 'scrt', 'sei', 'sgb', 'shib', 'snx', 'sol', 'spell', 'srm', 'ssv', 'storj', 'stx', 'sui', 'super', 'sushi', 'syn',
    't', 'tia', 'tlm', 'trac', 'tru', 'trx', 'uma', 'unfi', 'uni', 'vet', 'vtho', 'wemix', 'wif', 'wld', 'woo', 'xcn', 'xdc', 'xlm',
    'xmr', 'xrp', 'xtz', 'xyo', 'yfi', 'ygg', 'zec', 'zrx')

# pick sets: (venue, U, k)
PICKSETS: List[Tuple[str, int, int]] = (
    [("wide", U, k) for U, ks in ((10, (2, 3, 5)), (20, (2, 3, 5, 10)), (50, (2, 3, 5, 10))) for k in ks]
    + [("kraken", U, k) for U, ks in ((10, (2, 3, 5)), (20, (2, 3, 5, 10)), (50, (2, 3, 5, 10))) for k in ks]
    + [("firi", 7, k) for k in (1, 2, 3)])
REBALS = (1, 7, 30)
GATES = ("none", "btc_ma100", "btc_ma200", "abs30")
VENUE_U = sorted({(v, u) for v, u, _ in PICKSETS})       # distinct (venue, U) universes (7)


def sort_specs() -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for L in (7, 14, 30, 60, 90, 180):
        for s in (0, 7):
            out.append(dict(sort="mom", p1=L, p2=s))
    for L in (30, 90):
        out.append(dict(sort="momra", p1=L, p2=0))
    for L in (1, 3, 7, 14):
        out.append(dict(sort="rev", p1=L, p2=0))
    for name in ("lowvol", "highvol"):
        for w in (30, 90):
            out.append(dict(sort=name, p1=w, p2=0))
    for name in ("small", "large"):
        out.append(dict(sort=name, p1=0, p2=0))
    for name in ("liqhi", "liqlo"):
        for w in (30, 90):
            out.append(dict(sort=name, p1=w, p2=0))
    for name in ("vshockhi", "vshocklo"):
        for a, b in ((7, 90), (3, 30)):
            out.append(dict(sort=name, p1=a, p2=b))
    for name in ("nearhigh", "farhigh"):
        for w in (30, 90, 180):
            out.append(dict(sort=name, p1=w, p2=0))
    for i in (1, 2):
        out.append(dict(sort=f"rand{i}", p1=0, p2=0))
    return out


def all_params() -> List[Dict[str, Any]]:
    """12,000 param dicts: sort outermost, then pick set, rebal, gate (innermost)."""
    out = []
    for s in sort_specs():
        for (v, U, k) in PICKSETS:
            for r in REBALS:
                for g in GATES:
                    out.append(dict(s, venue=v, U=U, k=k, rebal=r, gate=g))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# panels
# ---------------------------------------------------------------------------------------------------------------------
class Panels:
    """Cleaned daily panels on the calendar IDX_START..last day: price (cleaned), ret (cleaned, NaN->0), mcap, vol, rank (PIT)."""

    def __init__(self, close: pd.DataFrame, mcap: pd.DataFrame, vol: pd.DataFrame, rank: pd.DataFrame):
        cols = sorted(set(rank.columns) & set(close.columns))
        end = close.index.max().normalize()
        idx = pd.date_range(IDX_START, end, freq="1D", tz="UTC")
        rx = lambda d: d.reindex(index=idx, columns=cols)
        raw = rx(close).astype(float)
        r = raw.pct_change(fill_method=None)
        self.n_glitch = int((r > GLITCH).sum().sum())
        rc = r.where(~(r > GLITCH), 0.0).fillna(0.0)
        # cleaned price: rebuilt from cleaned returns (level arbitrary), masked where the raw price is missing
        self.price = np.exp(np.log1p(rc).cumsum()).where(raw.notna())
        self.ret = rc
        self.cols = cols
        self.index = idx
        self.mcap = rx(mcap).astype(float)
        self.vol = rx(vol).astype(float)
        self.rank = rx(rank).astype(float)


def _load_extras(data: SearchData) -> Panels:
    if "xs_rank" not in data.extra:
        from ...datasets import spot_daily_wide as W
        u = W.load_universe_daily()
        u = u.sort_values(["time", "asset"])
        piv = lambda c: u.pivot(index="time", columns="asset", values=c)
        rank, mcap, vol = piv("rank_core"), piv("mcap"), piv("volume_usd")
        data.add_extra("xs_rank", rank); data.add_extra("xs_mcap", mcap); data.add_extra("xs_vol", vol)
        assets = sorted(rank.columns)
        data.add_extra("xs_close", data.panel("coinmetrics", assets))
    return Panels(data.extra["xs_close"], data.extra["xs_mcap"], data.extra["xs_vol"], data.extra["xs_rank"])


# ---------------------------------------------------------------------------------------------------------------------
# scores (rows <= d only)
# ---------------------------------------------------------------------------------------------------------------------
def _hash_uniform(seed_id: int, dayord: np.ndarray, cols: Sequence[str]) -> np.ndarray:
    ch = np.array([zlib.crc32(c.encode()) for c in cols], dtype=np.uint64)
    with np.errstate(over="ignore"):
        x = (np.uint64(seed_id) * np.uint64(0x9E3779B97F4A7C15) + dayord.astype(np.uint64)[:, None] * np.uint64(0xBF58476D1CE4E5B9)
             + ch[None, :] * np.uint64(0x94D049BB133111EB))
        x ^= x >> np.uint64(30); x *= np.uint64(0xBF58476D1CE4E5B9)
        x ^= x >> np.uint64(27); x *= np.uint64(0x94D049BB133111EB)
        x ^= x >> np.uint64(31)
    return (x >> np.uint64(11)).astype(np.float64) / float(1 << 53)


def ret_L(price: pd.DataFrame, L: int, s: int = 0) -> pd.DataFrame:
    return price.shift(s) / price.shift(s + L) - 1.0


def score(P: Panels, spec: Dict[str, Any]) -> np.ndarray:
    """Score matrix (T, A), NaN where undefined. Row d uses rows <= d."""
    s, p1, p2 = spec["sort"], spec["p1"], spec["p2"]
    pr = P.price
    r = pr.pct_change(fill_method=None)
    if s == "mom":
        x = ret_L(pr, p1, p2)
    elif s == "momra":
        x = ret_L(pr, p1) / r.rolling(p1, min_periods=p1).std()
    elif s == "rev":
        x = -ret_L(pr, p1)
    elif s in ("lowvol", "highvol"):
        sd = r.rolling(p1, min_periods=p1).std()
        x = -sd if s == "lowvol" else sd
    elif s in ("small", "large"):
        lm = np.log(P.mcap.where(P.mcap > 0))
        x = -lm if s == "small" else lm
    elif s in ("liqhi", "liqlo"):
        lv = np.log(P.vol.rolling(p1, min_periods=p1).mean().where(lambda v: v > 0))
        x = lv if s == "liqhi" else -lv
    elif s in ("vshockhi", "vshocklo"):
        va = P.vol.rolling(p1, min_periods=p1).mean(); vb = P.vol.rolling(p2, min_periods=p2).mean()
        sh = np.log(va.where(va > 0) / vb.where(vb > 0))
        x = sh if s == "vshockhi" else -sh
    elif s in ("nearhigh", "farhigh"):
        nh = pr / pr.rolling(p1, min_periods=p1).max()
        x = nh if s == "nearhigh" else -nh
    elif s.startswith("rand"):
        dayord = (P.index.asi8 // 86_400_000_000_000).astype(np.int64)
        x = pd.DataFrame(_hash_uniform(int(s[4:]), dayord, P.cols), index=P.index, columns=P.cols)
    else:
        raise ValueError(s)
    x = x.where(pr.notna())
    return x.replace([np.inf, -np.inf], np.nan).to_numpy(dtype=float)


# ---------------------------------------------------------------------------------------------------------------------
# eligibility / picks / simulation
# ---------------------------------------------------------------------------------------------------------------------
def venue_mask(cols: Sequence[str], venue: str) -> np.ndarray:
    if venue == "wide":
        return np.ones(len(cols), dtype=bool)
    lst = set(KRAKEN if venue == "kraken" else FIRI)
    return np.array([c in lst for c in cols])


def eligibility(P: Panels) -> Dict[Tuple[str, int], np.ndarray]:
    """(venue, U) -> bool (T, A): within-venue PIT-mcap rank <= U, price present, liquidity floor met (rows <= d)."""
    floor = (P.vol.rolling(30, min_periods=20).median() >= VOL_FLOOR).to_numpy()
    priced = P.price.notna().to_numpy()
    rk = P.rank.to_numpy()
    out = {}
    for v, U in VENUE_U:
        vm = venue_mask(P.cols, v)
        rkv = np.where(vm[None, :] & priced & np.isfinite(rk), rk, np.nan)
        wr = pd.DataFrame(rkv).rank(axis=1, method="first").to_numpy()
        out[(v, U)] = (wr <= U) & priced & floor
    return out


def pick_tensor(S: np.ndarray, elig: Dict[Tuple[str, int], np.ndarray], rows: np.ndarray) -> np.ndarray:
    """(len(rows), n_picksets, A) float32 target weights 1/k of the top-k eligible by score (stable ties by column order)."""
    A = S.shape[1]
    out = np.zeros((len(rows), len(PICKSETS), A), dtype=np.float32)
    ranks: Dict[Tuple[str, int], np.ndarray] = {}
    for key, E in elig.items():
        Er = E[rows] & np.isfinite(S[rows])
        sc = np.where(Er, S[rows], -np.inf)
        order = np.argsort(-sc, axis=1, kind="stable")
        rk = np.empty_like(order)
        np.put_along_axis(rk, order, np.arange(A)[None, :].repeat(len(rows), 0), axis=1)
        ranks[key] = (rk, Er)
    for m, (v, U, k) in enumerate(PICKSETS):
        rk, Er = ranks[(v, U)]
        out[:, m, :] = np.where(Er & (rk < k), np.float32(1.0 / k), np.float32(0.0))
    return out


def gate_matrix(P: Panels, rows: np.ndarray) -> np.ndarray:
    """(len(rows), 4) bool gate-on at decision rows, order GATES."""
    btc = P.price["btc"] if "btc" in P.price else pd.Series(np.nan, index=P.index)
    g = np.ones((len(rows), 4), dtype=bool)
    for j, n in ((1, 100), (2, 200)):
        ma = btc.rolling(n, min_periods=n).mean()
        g[:, j] = (btc > ma).to_numpy()[rows]
    return g


def window_rows(P: Panels) -> Tuple[np.ndarray, np.ndarray]:
    """Decision rows d (index positions) and held rows t = d+1 for held days 2018-01-01..last day."""
    held = np.where(P.index >= base.ANALYSIS_START)[0]
    held = held[held >= 1]
    return held - 1, held


class Ctx:
    """Signal-independent context: eligibility, gates, abs filter, calendar, returns (computed once per generate)."""

    def __init__(self, P: Panels):
        self.P = P
        self.d_rows, self.t_rows = window_rows(P)
        self.elig = eligibility(P)
        self.G = gate_matrix(P, self.d_rows)
        self.abs_ok = (ret_L(P.price, 30).to_numpy() > 0)[self.d_rows]
        self.dayord = (P.index.asi8 // 86_400_000_000_000).astype(np.int64)[self.d_rows]
        self.R = P.ret.to_numpy()[self.t_rows]


def simulate(ctx: Ctx, spec: Dict[str, Any], cfg: Sequence[Tuple[int, int, int]], record: bool = False):
    """cfg: list of (pickset index, rebal, gate index). Returns gross, turnover, exposure (T_w, n) and optionally weights (T_w, n, A)."""
    P, d_rows, G, abs_ok, dayord, R = ctx.P, ctx.d_rows, ctx.G, ctx.abs_ok, ctx.dayord, ctx.R
    S = score(P, spec)
    PW = pick_tensor(S, ctx.elig, d_rows)
    n, A, Tw = len(cfg), len(P.cols), len(d_rows)
    m_idx = np.array([c[0] for c in cfg]); reb = np.array([c[1] for c in cfg]); gi = np.array([c[2] for c in cfg])
    is_abs = (gi == 3)[:, None]
    gross = np.zeros((Tw, n)); tov = np.zeros((Tw, n)); expo = np.zeros((Tw, n))
    W = np.zeros((Tw, n, A), dtype=np.float32) if record else None
    p = np.zeros((n, A)); gprev = np.zeros(n, dtype=bool)
    for i in range(Tw):
        gon = G[i][gi]
        flip = gon & ~gprev
        refresh = flip | (dayord[i] % reb == 0) | (i == 0)
        tgt = PW[i][m_idx].astype(np.float64)
        if is_abs.any():
            tgt = np.where(is_abs, tgt * abs_ok[i][None, :], tgt)
        new = np.where(refresh[:, None], tgt, p)
        new = new * gon[:, None]
        tov[i] = np.abs(new - p).sum(axis=1)
        g = new @ R[i]
        gross[i] = g
        expo[i] = new.sum(axis=1)
        if record:
            W[i] = new
        p = new * (1.0 + R[i])[None, :] / (1.0 + g)[:, None]
        gprev = gon
    return (gross, tov, expo, W) if record else (gross, tov, expo)


class CrossSectionFamily(Family):
    name = "cross_section"
    seed = 20231231
    description = ("Top-k long-only rotation over the PIT wide universe (40 sorts x 25 pick sets x 3 rebalances x 4 gates), "
                   "wide/kraken/firi venue filters, drifting holdings, exact turnover.")

    def _prep(self, data: SearchData):
        P = _load_extras(data)
        params = all_params()
        return P, params

    def generate(self, data: SearchData) -> TrialSet:
        P, params = self._prep(data)
        ctx = Ctx(P)
        idx = P.index[ctx.t_rows]
        N = len(params)
        G = np.zeros((len(idx), N)); TO = np.zeros((len(idx), N)); EX = np.zeros((len(idx), N))
        per = len(PICKSETS) * len(REBALS) * len(GATES)
        cfg = [(m, r, g) for m in range(len(PICKSETS)) for r in REBALS for g in range(len(GATES))]
        for j, spec in enumerate(sort_specs()):
            g, t, e = simulate(ctx, spec, cfg)
            G[:, j * per:(j + 1) * per] = g; TO[:, j * per:(j + 1) * per] = t; EX[:, j * per:(j + 1) * per] = e
        ts = TrialSet.from_gross(self.name, G, TO, EX, params, idx, seed=self.seed)
        ts.meta.attrs["n_glitch_returns_zeroed"] = P.n_glitch
        return ts

    def weights_for(self, data: SearchData, config_id: str) -> pd.DataFrame:
        i = int(config_id.split(":")[1])
        params = all_params(); p = params[i]
        P, _ = self._prep(data)
        spec = {k: p[k] for k in ("sort", "p1", "p2")}
        m = PICKSETS.index((p["venue"], p["U"], p["k"]))
        cfg = [(m, p["rebal"], GATES.index(p["gate"]))]
        ctx = Ctx(P)
        _, _, _, W = simulate(ctx, spec, cfg, record=True)
        return pd.DataFrame(W[:, 0, :].astype(float), index=P.index[ctx.t_rows], columns=P.cols)


FAMILY = CrossSectionFamily()
