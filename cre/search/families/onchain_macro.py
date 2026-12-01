"""Family `onchain_macro`: slow regime gates on BTC / ETH exposure built from lagged on-chain data, stablecoin supply, DeFi TVL,
Fear and Greed, FRED/ALFRED macro (point-in-time vintages, lag offsets), VIX/SPX/DXY/gold and friends, plus fixed-voter composites.

Pre-registration: experiments/prereg/search_onchain_macro.md (grid fixed there; planned N = 5540; no additions without an amendment).

Conventions (cre/search/base.py): weights[t] is HELD over day t and decided with rows <= t-1 (one-bar lag, `lag1`). On top of that every
source carries a publication lag (label d is usable at row d + L): CoinMetrics/blockchain.com/DefiLlama 2 days (revised), Fear and Greed 1,
Yahoo closes 1, FRED daily/weekly `lag_days_conservative` (1), ALFRED vintage date + 1 + xlag, Fed net liquidity 1 + xlag.
Undefined gate (NaN) => flat (weight 0). Net = gross - turnover * 0.0090 (done by TrialSet). Nothing is ranked or selected here.
"""
from __future__ import annotations

import itertools
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from .. import base
from ..base import ANALYSIS_START, Family, SearchData, TrialSet

FAMILY_NAME = "onchain_macro"
ASSETS = ["BTC", "ETH"]
W_OFF = [0.0, 0.5]

# ---------------------------------------------------------------------------------------------------------------------
# feature registry
# ---------------------------------------------------------------------------------------------------------------------
ONCHAIN_BTC = ["adr", "txc", "fee", "mvrv", "mvrvz", "nf7", "nf30", "exsh", "nvtc", "hash", "nvtu"]
ONCHAIN_ETH = ["adr", "txc", "fee", "mvrv", "mvrvz", "nf7", "nf30", "exsh", "nvtc"]
ASSET_FEATURES = set(ONCHAIN_BTC)
COMMON = [("stbl", None), ("stbl2", None), ("ssr", None), ("tvl", None), ("fng", None), ("vix", None), ("spx", None),
          ("dxy", None), ("gold", None), ("move", None), ("hyg", None), ("tlt", None), ("dgs10", None), ("t10y2y", None),
          ("dff", None), ("dfii10", None), ("t10yie", None), ("netliq", 0), ("netliq", 14)]
ALFRED_SERIES = ["cpi", "payems", "unrate", "indpro", "m2"]
ALFRED_ID = {"cpi": ("CPIAUCSL", "yoy"), "payems": ("PAYEMS", "yoy"), "unrate": ("UNRATE", "level"),
             "indpro": ("INDPRO", "yoy"), "m2": ("M2SL", "yoy")}
SIGNED = {"mvrvz", "nf7", "nf30", "dgs10", "t10y2y", "dff", "dfii10", "t10yie"} | set(ALFRED_SERIES)
ABS_FEATURES = [("mvrv", [1.0, 1.5, 2.0, 2.5, 3.0]), ("mvrvz", [0.0, 1.0, 2.0, 3.0]), ("nf7", [0.0]), ("nf30", [0.0]),
                ("fng", [20.0, 30.0, 40.0, 50.0, 60.0, 70.0]), ("vix", [15.0, 20.0, 25.0, 30.0, 35.0]), ("t10y2y", [0.0])]
LAG_REVISED = 2          # CoinMetrics, blockchain.com, DefiLlama (catalog: 2 days for revised on-chain / flows)
LAG_DAILY = 1            # Fear and Greed, Yahoo closes
TVL_START = pd.Timestamp("2019-07-01", tz="UTC")
FFILL = dict(onchain=7, market=10, weekly=14, alfred=70)
FRED_LAG = {"dgs10": 1, "t10y2y": 1, "dff": 1, "dfii10": 1, "t10yie": 1}    # == FRED_META lag_days_conservative (tested)
FRED_ID = {"dgs10": "DGS10", "t10y2y": "T10Y2Y", "dff": "DFF", "dfii10": "DFII10", "t10yie": "T10YIE"}
YAHOO_ID = {"vix": "VIX", "spx": "SPX", "dxy": "DXY", "gold": "GOLD_FUT", "move": "MOVE", "hyg": "HYG", "tlt": "TLT"}
CM_COLS = ["AdrActCnt", "TxTfrCnt", "FeeTotNtv", "CapMVRVCur", "CapMrktCurUSD", "FlowInExUSD", "FlowOutExUSD", "SplyExUSD", "HashRate"]

# voters of the composites: (feature, direction, xlag); direction up = SMA_s > SMA_l, down = SMA_s < SMA_l
VOTERS = {
    "macro": [("vix", "down", None), ("spx", "up", None), ("dxy", "down", None), ("hyg", "up", None)],
    "liquidity": [("stbl", "up", None), ("tvl", "up", None), ("netliq", "up", 0), ("fng", "up", None)],
    "onchain": [("adr", "up", None), ("txc", "up", None), ("exsh", "down", None), ("nf30", "down", None)],
}
VOTERS["all"] = VOTERS["macro"] + VOTERS["liquidity"] + VOTERS["onchain"]
VOTE_H = [(7, 30), (30, 90), (50, 200)]
VOTE_MODES = ["frac", "maj", "all"]
VOTE_BASES = ["hold", "sma200"]

_KEYS = ("asset", "model", "feature", "vint", "xlag", "tf", "n", "s", "l", "L", "q", "thr", "side", "w_off", "base", "set", "h", "mode")


def _spec(**kw) -> Dict:
    d = {k: None for k in _KEYS}
    d.update(kw)
    return d


def _std_tf() -> List[Dict]:
    """The 38 STD gates (without w_off)."""
    out = []
    for n in [7, 30, 90]:
        for side in ["pos", "neg"]:
            out.append(dict(tf="mom", n=n, side=side))
    for (s, l) in [(7, 30), (30, 90), (30, 180), (50, 200)]:
        for side in ["pos", "neg"]:
            out.append(dict(tf="ma", s=s, l=l, side=side))
    for L in [365, 730]:
        for q in [0.25, 0.5, 0.75]:
            for side in ["above", "below"]:
                out.append(dict(tf="rank", L=L, q=q, side=side))
    for L in [180, 365]:
        for thr in [-1.0, 0.0, 1.0]:
            for side in ["above", "below"]:
                out.append(dict(tf="z", L=L, thr=thr, side=side))
    return out


def _slow_tf() -> List[Dict]:
    """The 10 SLOW gates (ALFRED variants)."""
    out = []
    for n in [90, 180]:
        for side in ["pos", "neg"]:
            out.append(dict(tf="mom", n=n, side=side))
    for q in [0.25, 0.5, 0.75]:
        for side in ["above", "below"]:
            out.append(dict(tf="rank", L=730, q=q, side=side))
    return out


STD_TF, SLOW_TF = _std_tf(), _slow_tf()
assert len(STD_TF) == 38 and len(SLOW_TF) == 10


def _with_woff(base_spec: Dict, tfs: List[Dict]) -> List[Dict]:
    return [dict(base_spec, **tf, w_off=w) for tf in tfs for w in W_OFF]


def _catalog() -> List[Dict]:
    out: List[Dict] = []
    for a, feats in (("BTC", ONCHAIN_BTC), ("ETH", ONCHAIN_ETH)):                     # 1. on-chain STD
        for f in feats:
            out += _with_woff(_spec(asset=a, model="std", feature=f), STD_TF)
    for a in ASSETS:                                                                  # 2. common STD
        for f, xl in COMMON:
            out += _with_woff(_spec(asset=a, model="std", feature=f, xlag=xl), STD_TF)
    for a in ASSETS:                                                                  # 3. abs
        for f, thrs in ABS_FEATURES:
            for thr in thrs:
                for side in ["above", "below"]:
                    for w in W_OFF:
                        out.append(_spec(asset=a, model="abs", feature=f, tf="abs", thr=thr, side=side, w_off=w))
    for a in ASSETS:                                                                  # 4. ALFRED
        for f in ALFRED_SERIES:
            for vint in ["first", "rt"]:
                for xl in [0, 14]:
                    out += _with_woff(_spec(asset=a, model="std", feature=f, vint=vint, xlag=xl), SLOW_TF)
    for a in ASSETS:                                                                  # 5. composites
        for st in ["macro", "liquidity", "onchain", "all"]:
            for (s, l) in VOTE_H:
                for mode in VOTE_MODES:
                    for bs in VOTE_BASES:
                        out.append(_spec(asset=a, model="vote", set=st, s=s, l=l, h=f"{s}/{l}", mode=mode, base=bs))
    for a in ASSETS:                                                                  # 6. controls
        for w in [1.0, 0.5]:
            out.append(_spec(asset=a, model="const", w_off=w))
    return out


CATALOG = _catalog()
PLANNED_N = len(CATALOG)
assert PLANNED_N == 5540, PLANNED_N


def catalog() -> List[Dict]:
    """All configurations in id order (data-independent)."""
    return CATALOG


def _group_key(s: Dict):
    if s["model"] == "vote":
        return (s["asset"], "vote", s["set"], s["h"])
    return (s["asset"], s["model"], s["feature"], s["vint"], s["xlag"])


def _groups() -> List[Tuple[int, int, str]]:
    out, i = [], 0
    for _, grp in itertools.groupby(CATALOG, key=_group_key):
        n = len(list(grp))
        out.append((i, i + n, CATALOG[i]["asset"]))
        i += n
    return out


GROUPS = _groups()


# ---------------------------------------------------------------------------------------------------------------------
# raw data loading (everything goes through data.add_extra => truncated and asserted)
# ---------------------------------------------------------------------------------------------------------------------
def _clean(s: pd.Series | pd.DataFrame):
    s = s[~s.index.duplicated(keep="last")].sort_index()
    idx = pd.DatetimeIndex(s.index)
    idx = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
    s = s.copy()
    s.index = idx.normalize()
    return s


def _alfred_frame(series: str, kind: str) -> pd.DataFrame:
    """Columns `first` and `rt`, indexed by the snapshot (vintage) date at which each value was observable."""
    from ...datasets import sentiment_macro as S
    v = S.alfred_vintages(series)
    v["obs_date"] = pd.DatetimeIndex(v["obs_date"]).normalize()
    v["vintage"] = pd.DatetimeIndex(v["vintage"]).normalize()
    # first release of each observation
    f = v.sort_values(["obs_date", "vintage"]).groupby("obs_date").first()
    mi = pd.date_range(f.index.min(), f.index.max(), freq="MS", tz="UTC")
    val, vin = f["value"].reindex(mi), f["vintage"].reindex(mi)
    x = val / val.shift(12) - 1.0 if kind == "yoy" else val
    first = pd.Series(x.to_numpy(), index=pd.DatetimeIndex(vin.to_numpy())).dropna()
    first = first[~first.index.duplicated(keep="last")].sort_index()
    # real-time value as seen inside each snapshot panel
    rt = {}
    for vd, g in v.groupby("vintage"):
        p = g.sort_values("obs_date").set_index("obs_date")["value"]
        last = p.iloc[-1]
        if kind == "yoy":
            ref = p.get(p.index[-1] - pd.DateOffset(years=1), np.nan)
            rt[vd] = last / ref - 1.0 if ref == ref and ref != 0 else np.nan
        else:
            rt[vd] = last
    rt = pd.Series(rt).dropna().sort_index()
    return pd.DataFrame({"first": first, "rt": rt}).sort_index()


def _load_extras(data: SearchData) -> None:
    """Load every raw source needed (labels as published, NO lag applied here) and register it with the SearchData."""
    from ...datasets import onchain as O
    from ...datasets import sentiment_macro as S
    ex = data.extra
    for a in ASSETS:
        k = f"om_cm_{a}"
        if k not in ex:
            try:
                d = O.load_coinmetrics_asset(a.lower(), metrics=[c for c in CM_COLS if c != "HashRate" or a == "BTC"])
                data.add_extra(k, _clean(d.astype(float)))
            except FileNotFoundError:
                pass
    if "om_bc" not in ex:
        data.add_extra("om_bc", _clean(O.load_blockchain_com("estimated-transaction-volume-usd").astype(float).to_frame("txvol")))
    if "om_defi" not in ex:
        d = pd.concat({"stbl": _clean(O.load_stablecoin_total()["totalCirculatingUSD"]),
                       "usdt": _clean(O.load_stablecoin("USDT")["totalCirculatingUSD"]),
                       "usdc": _clean(O.load_stablecoin("USDC")["totalCirculatingUSD"]),
                       "tvl": _clean(O.load_tvl().astype(float))}, axis=1).sort_index()
        data.add_extra("om_defi", d.astype(float))
    if "om_fng" not in ex:
        data.add_extra("om_fng", _clean(S.fear_greed(available=False)[["fng"]].astype(float)))
    if "om_yahoo" not in ex:
        d = pd.concat({k: _clean(S.yahoo(v, available=False)["close"].astype(float)) for k, v in YAHOO_ID.items()}, axis=1).sort_index()
        data.add_extra("om_yahoo", d)
    if "om_fred" not in ex:
        cols = {k: _clean(S.fred(v, available=False).astype(float)) for k, v in FRED_ID.items()}
        for k, v in (("walcl", "WALCL"), ("wtregen", "WTREGEN"), ("rrp", "RRPONTSYD")):
            cols[k] = _clean(S.fred(v, available=False).astype(float))
        data.add_extra("om_fred", pd.concat(cols, axis=1).sort_index())
    if "om_alfred" not in ex:
        cols = {}
        for k, (sid, kind) in ALFRED_ID.items():
            fr = _alfred_frame(sid, kind)
            cols[f"{k}_first"], cols[f"{k}_rt"] = fr["first"], fr["rt"]
        data.add_extra("om_alfred", pd.concat(cols, axis=1).sort_index())


# ---------------------------------------------------------------------------------------------------------------------
# features and gates
# ---------------------------------------------------------------------------------------------------------------------
def _nz(x: pd.Series) -> pd.Series:
    return x.replace([np.inf, -np.inf], np.nan)


class Features:
    """Memoised lagged daily feature series on the master daily calendar and gate conditions (all causal)."""

    def __init__(self, data: SearchData):
        _load_extras(data)
        self.data = data
        close = data.close
        self.cal = pd.date_range(close.index.min(), close.index.max(), freq="1D", tz="UTC", name="date")
        self.ret = data.returns.reindex(self.cal)
        self.px = close.reindex(self.cal)
        self._s: Dict = {}
        self._c: Dict = {}
        self._r: Dict = {}

    # -- publication lag + forward fill ------------------------------------------------------------------------------
    def _known(self, s: pd.Series, lag: int, limit: int) -> pd.Series:
        s = s[~s.index.duplicated(keep="last")].sort_index().dropna()
        s = s.copy()
        s.index = s.index + pd.Timedelta(days=int(lag))
        u = s.index.union(self.cal)
        return s.reindex(u).ffill(limit=limit).reindex(self.cal).astype(float)

    def _onchain(self, a: str, f: str) -> Optional[pd.Series]:
        c = self.data.extra.get(f"om_cm_{a}")
        if c is None or len(c) == 0:
            return None
        c = c.asfreq("D")
        cap = c["CapMrktCurUSD"]
        if f == "adr":
            x = c["AdrActCnt"]
        elif f == "txc":
            x = c["TxTfrCnt"]
        elif f == "fee":
            x = c["FeeTotNtv"]
        elif f == "mvrv":
            x = c["CapMVRVCur"]
        elif f == "mvrvz":
            real = cap / c["CapMVRVCur"]
            x = (cap - real) / cap.expanding(min_periods=365).std()
        elif f in ("nf7", "nf30"):
            nf = (c["FlowInExUSD"] - c["FlowOutExUSD"]) / cap
            n = 7 if f == "nf7" else 30
            x = nf.rolling(n, min_periods=n).mean()
        elif f == "exsh":
            x = c["SplyExUSD"] / cap
        elif f == "nvtc":
            x = cap / c["TxTfrCnt"].where(c["TxTfrCnt"] > 0)
        elif f == "hash":
            x = c["HashRate"] if "HashRate" in c else None
            if x is None:
                return None
        elif f == "nvtu":
            bc = self.data.extra["om_bc"]["txvol"].asfreq("D").rolling(90, min_periods=90).mean()
            x = cap / bc.reindex(c.index).where(lambda v: v > 0)
        else:
            raise KeyError(f)
        return self._known(_nz(x), LAG_REVISED, FFILL["onchain"])

    def series(self, f: str, asset: str, vint: Optional[str] = None, xlag: Optional[int] = None) -> Optional[pd.Series]:
        key = (f, asset if f in ASSET_FEATURES else None, vint, xlag)
        if key in self._s:
            return self._s[key]
        ex = self.data.extra
        x: Optional[pd.Series]
        if f in ASSET_FEATURES:
            x = self._onchain(asset, f)
        elif f in ("stbl", "stbl2", "tvl"):
            d = ex["om_defi"]
            if f == "stbl":
                raw = d["stbl"]
            elif f == "stbl2":
                raw = (d["usdt"] + d["usdc"].fillna(0.0)).where(d["usdt"].notna())
            else:
                raw = d["tvl"].where(d.index >= TVL_START)
            x = self._known(raw.dropna(), LAG_REVISED, FFILL["onchain"])
        elif f == "ssr":
            c = ex.get("om_cm_BTC")
            if c is None:
                x = None
            else:
                stbl = ex["om_defi"]["stbl"].asfreq("D")
                x = self._known(_nz(c["CapMrktCurUSD"].asfreq("D") / stbl.reindex(c["CapMrktCurUSD"].asfreq("D").index).where(lambda v: v > 0)),
                                LAG_REVISED, FFILL["onchain"])
        elif f == "fng":
            x = self._known(ex["om_fng"]["fng"], LAG_DAILY, FFILL["onchain"])
        elif f in YAHOO_ID:
            x = self._known(ex["om_yahoo"][f], LAG_DAILY, FFILL["market"])
        elif f in FRED_ID:
            x = self._known(ex["om_fred"][f], FRED_LAG[f], FFILL["market"])
        elif f == "netliq":
            d = ex["om_fred"]
            idx = pd.date_range(d.index.min(), d.index.max(), freq="1D", tz="UTC")
            w = d[["walcl", "wtregen", "rrp"]].reindex(idx).ffill(limit=FFILL["weekly"])
            nl = w["walcl"] - w["wtregen"] - 1000.0 * w["rrp"]
            x = self._known(nl.dropna(), 1 + int(xlag or 0), FFILL["market"])
        elif f in ALFRED_SERIES:
            x = self._known(ex["om_alfred"][f"{f}_{vint}"].dropna(), 1 + int(xlag or 0), FFILL["alfred"])
        else:
            raise KeyError(f)
        self._s[key] = x
        return x

    # -- gate conditions ---------------------------------------------------------------------------------------------
    def _roll(self, skey, kind, L, q=None):
        k = (skey, kind, L, q)
        if k not in self._r:
            x = self._s[skey]
            r = x.rolling(L, min_periods=L)
            self._r[k] = r.quantile(q) if kind == "q" else (r.mean() if kind == "mean" else (r.std() if kind == "std" else r.mean()))
        return self._r[k]

    def cond(self, skey, kind: str, tf: Dict) -> np.ndarray:
        """Float array (T,) of 1/0/NaN for one gate on one feature series (key `skey` of `series`)."""
        ck = (skey, tuple(sorted((k, v) for k, v in tf.items())))
        if ck in self._c:
            return self._c[ck]
        x = self._s[skey]
        t, side = tf["tf"], tf["side"]
        if t == "mom":
            n = tf["n"]
            d = _nz(x / x.shift(n) - 1.0) if kind == "pos" else x - x.shift(n)
            valid = d.notna()
            c = (d > 0) if side == "pos" else (d < 0)
        elif t == "ma":
            ms, ml = self._roll(skey, "mean", tf["s"]), self._roll(skey, "mean", tf["l"])
            valid = ms.notna() & ml.notna()
            c = (ms > ml) if side == "pos" else (ms < ml)
        elif t == "rank":
            q = self._roll(skey, "q", tf["L"], tf["q"])
            valid = x.notna() & q.notna()
            c = (x > q) if side == "above" else (x < q)
        elif t == "z":
            m, sd = self._roll(skey, "mean", tf["L"]), self._roll(skey, "std", tf["L"])
            z = (x - m) / sd.where(sd > 0)
            valid = z.notna()
            c = (z > tf["thr"]) if side == "above" else (z < tf["thr"])
        elif t == "abs":
            valid = x.notna()
            c = (x > tf["thr"]) if side == "above" else (x < tf["thr"])
        else:
            raise KeyError(t)
        out = np.where(valid.to_numpy(), c.to_numpy().astype(float), np.nan)
        self._c[ck] = out
        return out

    def key_of(self, f: str, asset: str, vint=None, xlag=None):
        return (f, asset if f in ASSET_FEATURES else None, vint, xlag)


def _kind(f: str) -> str:
    return "signed" if f in SIGNED else "pos"


def _tfdict(s: Dict) -> Dict:
    return {k: s[k] for k in ("tf", "n", "s", "l", "L", "q", "thr", "side") if s.get(k) is not None}


def _group_signal(F: Features, specs: List[Dict]) -> np.ndarray:
    """UN-lagged signal (weights decided at the close of row t), shape (T_cal, len(specs)); NaN = undefined (=> flat)."""
    T = len(F.cal)
    S = np.full((T, len(specs)), np.nan)
    sp0 = specs[0]
    asset, model = sp0["asset"], sp0["model"]
    if model == "const":
        for j, s in enumerate(specs):
            S[:, j] = s["w_off"]
        return S
    if model in ("std", "abs"):
        x = F.series(sp0["feature"], asset, sp0["vint"], sp0["xlag"])
        if x is None:
            return S
        skey = F.key_of(sp0["feature"], asset, sp0["vint"], sp0["xlag"])
        kind = _kind(sp0["feature"])
        for j, s in enumerate(specs):
            c = F.cond(skey, kind, _tfdict(s))
            S[:, j] = s["w_off"] + (1.0 - s["w_off"]) * c
        return S
    if model == "vote":
        px = F.px[asset].astype(float)
        sma = px.rolling(200, min_periods=200).mean()
        trend = np.where((px.notna() & sma.notna()).to_numpy(), (px > sma).to_numpy().astype(float), np.nan)
        cache: Dict = {}
        for j, s in enumerate(specs):
            ck = (s["set"], s["s"], s["l"])
            if ck not in cache:
                cols = []
                for (f, d, xl) in VOTERS[s["set"]]:
                    x = F.series(f, asset, None, xl)
                    if x is None:
                        continue
                    cols.append(F.cond(F.key_of(f, asset, None, xl), _kind(f),
                                       dict(tf="ma", s=s["s"], l=s["l"], side="pos" if d == "up" else "neg")))
                if not cols:
                    cache[ck] = np.full(T, np.nan)
                else:
                    V = np.column_stack(cols)
                    cnt = np.isfinite(V).sum(axis=1)
                    with np.errstate(invalid="ignore"):
                        frac = np.where(cnt >= 2, np.nansum(V, axis=1) / np.maximum(cnt, 1), np.nan)
                    cache[ck] = frac
            frac = cache[ck]
            with np.errstate(invalid="ignore"):
                g = frac if s["mode"] == "frac" else (np.where(np.isfinite(frac), (frac >= 0.5).astype(float), np.nan) if s["mode"] == "maj"
                                                      else np.where(np.isfinite(frac), (frac >= 1.0 - 1e-12).astype(float), np.nan))
            S[:, j] = g * trend if s["base"] == "sma200" else g
        return S
    raise KeyError(model)


def _finish(S: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """lag1 (weights[t] = signal[t-1]); returns (weights with NaN -> 0, undefined mask)."""
    W = np.concatenate([np.full((1, S.shape[1]), np.nan), S[:-1]], axis=0)
    und = ~np.isfinite(W)
    return np.where(und, 0.0, W), und


# ---------------------------------------------------------------------------------------------------------------------
# the family
# ---------------------------------------------------------------------------------------------------------------------
class OnchainMacroFamily(Family):
    name = FAMILY_NAME
    seed = 20231231
    description = "slow on-chain / stablecoin / TVL / F&G / macro regime gates on BTC and ETH exposure"

    def generate(self, data: SearchData) -> TrialSet:
        F = Features(data)
        cal = F.cal
        win = np.where(cal >= ANALYSIS_START)[0]
        if len(win) == 0:
            raise ValueError("data does not reach the analysis window")
        w0 = win[0]
        idx = cal[w0:]
        n = len(CATALOG)
        gross = np.zeros((len(idx), n)); tov = np.zeros((len(idx), n)); expo = np.zeros((len(idx), n))
        und_cnt = np.zeros(n, dtype=int)
        for (lo, hi, asset) in GROUPS:
            if asset not in F.ret.columns:
                und_cnt[lo:hi] = len(idx)
                continue
            specs = CATALOG[lo:hi]
            W, und = _finish(_group_signal(F, specs))
            Wc = W[w0:]
            r = np.nan_to_num(F.ret[asset].to_numpy(dtype=float)[w0:], nan=0.0)
            gross[:, lo:hi] = Wc * r[:, None]
            tov[:, lo:hi] = base.turnover_from_weights(Wc)
            expo[:, lo:hi] = np.abs(Wc)
            und_cnt[lo:hi] = und[w0:].sum(axis=0)
        failed = (np.abs(expo).sum(axis=0) == 0)
        ts = TrialSet.from_gross(self.name, gross, tov, expo, CATALOG, idx, seed=self.seed, failed=failed)
        ts.meta["n_gate_undefined"] = und_cnt.astype(int)
        return ts

    def weights_for(self, data: SearchData, config_id: str) -> pd.DataFrame:
        i = int(config_id.split(":")[1])
        lo, hi, asset = next(g for g in GROUPS if g[0] <= i < g[1])
        F = Features(data)
        W, _ = _finish(_group_signal(F, CATALOG[lo:hi]))
        out = pd.DataFrame(0.0, index=data.close.index, columns=data.close.columns)
        if asset in out.columns:
            out[asset] = pd.Series(W[:, i - lo], index=F.cal).reindex(out.index).fillna(0.0)
        return out


FAMILY = OnchainMacroFamily()


def get_family() -> Family:
    return FAMILY
