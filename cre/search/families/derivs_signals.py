"""Family `derivs_signals`: derivatives-as-signal for SPOT long/flat (funding level / z / percentile / change, premium index,
futures taker ratio, open interest, long/short ratios, DVOL, composites, market-wide funding). Contrarian and confirming variants.

Pre-registration: experiments/prereg/search_derivs_signals.md (grid fixed there; planned N = 8720; no additions without an amendment).

Conventions (cre/search/base.py): weights[t] is HELD over day t and decided with rows <= t-1 (one-bar lag). Metrics (OI, long/short) and DVOL
carry one EXTRA day of lag (label moved forward in `_daily_metrics` / `_daily_dvol`). NaN signal => flat. Net = gross - turnover*0.0090 (TrialSet).
Spot long/flat: no funding carry. Nothing is ranked or selected here.
"""
from __future__ import annotations

import math
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

from .. import base
from ..base import Family, SearchData, TrialSet, search_calendar

FAMILY_NAME = "derivs_signals"
FUND_ASSETS = list(base.DEFAULT_ASSETS)                                   # 20 assets with Binance UM funding
PREM_ASSETS = ["BTC", "ETH", "BNB", "XRP", "ADA", "LTC", "TRX", "XLM", "ETC", "LINK", "DOGE", "SOL", "DOT", "AVAX", "MATIC", "ATOM"]
BASKET = ["BTC", "ETH", "BNB", "XRP", "ADA", "LTC", "SOL"]                # B7, equal weight 1/7
BASKET_NAME = "B7"
PRIMARY = ["BTC", "ETH"]                                                  # also OI / LS / DVOL / composites / market funding
GATES_PRIMARY = ["none", "sma100"]
FI_START = pd.Timestamp("2019-01-01", tz="UTC")                           # feature calendar start (all raw series start later)

_KEYS = ("x", "n", "m", "L", "tail", "thr", "act", "mask", "a", "b", "gate")
Z6 = [("above", 0.5), ("above", 1.0), ("above", 2.0), ("below", -0.5), ("below", -1.0), ("below", -2.0)]
ACTS = ["long_when", "flat_when"]
RANK_X = {"f_rank"}


def _spec(**kw) -> Dict:
    d = {k: None for k in _KEYS}
    d.update(kw)
    return d


def _thr_specs(x: str, tt, acts=ACTS, **kw) -> List[Dict]:
    return [_spec(x=x, tail=t, thr=v, act=a, **kw) for (t, v) in tt for a in acts]


def _funding_specs() -> List[Dict]:
    out: List[Dict] = []
    lvl = [("above", 10.0), ("above", 20.0), ("above", 40.0), ("below", 0.0), ("below", -10.0)]
    for n in [1, 7, 30]:
        out += _thr_specs("f_level", lvl, n=n)
    for n in [1, 7]:
        for L in [30, 90, 180]:
            out += _thr_specs("f_z", Z6, n=n, L=L)
    rk = [("above", 0.8), ("above", 0.9), ("above", 0.95), ("below", 0.2), ("below", 0.1), ("below", 0.05)]
    for n in [1, 7]:
        for L in [90, 365]:
            out += _thr_specs("f_rank", rk, n=n, L=L)
    ch = [("above", 0.0), ("above", 10.0), ("below", -10.0)]
    for (n, m) in [(3, 14), (7, 30), (14, 60), (7, 90)]:
        out += _thr_specs("f_chg", ch, n=n, m=m)
    return out


def _z_specs(x: str, ns, Ls) -> List[Dict]:
    out: List[Dict] = []
    for n in ns:
        for L in Ls:
            out += _thr_specs(x, Z6, n=n, L=L)
    return out


def _prem_specs() -> List[Dict]:
    return _z_specs("p_z", [1, 7], [30, 90])


def _taker_specs() -> List[Dict]:
    return _z_specs("t_z", [1, 7], [30, 90])


def _oi_specs() -> List[Dict]:
    out: List[Dict] = []
    for n in [1, 3, 7, 14]:
        for L in [60, 180]:
            out += _thr_specs("oi_chgz", Z6, n=n, L=L)
    for n in [1, 7]:
        for L in [90, 180, 365]:
            out += _thr_specs("oi_levz", Z6, n=n, L=L)
    for n in [3, 7, 14, 30]:
        for mask in range(1, 15):
            out.append(_spec(x="oi_quad", n=n, mask=mask))
    return out


def _ls_specs() -> List[Dict]:
    out: List[Dict] = []
    for x in ["ls_g_z", "ls_ta_z", "ls_tp_z", "ls_sp_z"]:
        out += _z_specs(x, [1, 7], [60, 180])
    return out


def _dvol_specs() -> List[Dict]:
    out: List[Dict] = []
    for n in [1, 7]:
        for L in [30, 90, 180]:
            out += _thr_specs("dv_z", Z6, n=n, L=L)
    for m in [1, 3, 7]:
        for L in [60, 180]:
            out += _thr_specs("dv_chgz", Z6, m=m, L=L)
    return out


def _comp_specs() -> List[Dict]:
    out: List[Dict] = []
    for n in [3, 7]:
        for m in [3, 7]:
            for a in [0.5, 1.0, 1.5]:
                for b in [0.0, 0.5, 1.0]:
                    for act in ACTS:
                        out.append(_spec(x="crowd", n=n, m=m, L=90, a=a, b=b, act=act))
    for n in [3, 7]:
        for m in [3, 7]:
            for a in [0.5, 1.0]:
                for b in [0.0, 0.5, 1.0]:
                    for act in ACTS:
                        out.append(_spec(x="capit", n=n, m=m, L=90, a=a, b=b, act=act))
    return out


def _mkt_specs() -> List[Dict]:
    return _z_specs("mkt_fz", [1, 7], [30, 90, 180])


GROUP_SPECS = {"F": _funding_specs(), "P": _prem_specs(), "T": _taker_specs(), "O": _oi_specs(), "L": _ls_specs(),
               "D": _dvol_specs(), "C": _comp_specs(), "M": _mkt_specs()}
assert [len(GROUP_SPECS[g]) for g in "FPTOLDCM"] == [174, 48, 48, 224, 192, 144, 120, 72]


def _with_gates(specs: List[Dict], gates: List[str]) -> List[Dict]:
    return [dict(s, gate=g) for s in specs for g in gates]


def blocks() -> List[Dict]:
    """Ordered blocks (scope, asset, group, specs): the catalog is their concatenation (data-independent)."""
    out: List[Dict] = []

    def add(scope, asset, grp, gates):
        out.append(dict(scope=scope, asset=asset, group=grp, specs=_with_gates(GROUP_SPECS[grp], gates)))

    for grp, assets in (("F", FUND_ASSETS), ("P", PREM_ASSETS), ("T", PREM_ASSETS)):
        for a in assets:
            add("single", a, grp, GATES_PRIMARY if a in PRIMARY else ["none"])
        add("basket", BASKET_NAME, grp, GATES_PRIMARY)
    for grp in ("O", "L", "D"):
        for a in PRIMARY:
            add("single", a, grp, GATES_PRIMARY)
    for grp in ("C", "M"):
        for a in PRIMARY:
            add("single", a, grp, ["none"])
    return out


BLOCKS = blocks()
OFFSETS: List[int] = []
_o = 0
for _b in BLOCKS:
    OFFSETS.append(_o)
    _o += len(_b["specs"])
PLANNED_N = _o
assert PLANNED_N == 8720


def catalog() -> List[Dict]:
    out: List[Dict] = []
    for b in BLOCKS:
        out += [dict(scope=b["scope"], asset=b["asset"], group=b["group"], **s) for s in b["specs"]]
    return out


# ---------------------------------------------------------------------------------------------------------------------
# raw -> daily series (pure, testable). All indices are UTC midnight dates.
# ---------------------------------------------------------------------------------------------------------------------
def _day(idx: pd.DatetimeIndex) -> pd.DatetimeIndex:
    return idx.round("1min").normalize()          # ms jitter of settlement stamps removed


def _daily_funding(raw: pd.DataFrame) -> pd.Series:
    """Daily funding = SUM of the rates of settlements stamped in the calendar day (fraction per day). Known at the end of the day."""
    s = raw["funding_rate"].astype(float)
    return s.groupby(_day(s.index)).sum(min_count=1)


def _daily_premium(raw: pd.DataFrame) -> pd.Series:
    s = raw["close"].astype(float)
    s.index = _day(s.index)
    return s[~s.index.duplicated(keep="last")]


def _daily_taker(raw: pd.DataFrame) -> pd.Series:
    v, tb = raw["volume"].astype(float), raw["taker_buy_volume"].astype(float)
    sell = v - tb
    ok = (v > 0) & (tb > 0) & (sell > 0)
    s = np.log(tb.where(ok) / sell.where(ok))
    s.index = _day(s.index)
    return s[~s.index.duplicated(keep="last")]


def _daily_metrics(raw: pd.DataFrame) -> pd.DataFrame:
    """OI (last non-NaN snapshot of the day, coin units) and log long/short ratios (mean of the day's snapshots). The label is moved
    forward by ONE day (published next day, may be back-snapped): the value labelled D is the measurement of day D-1."""
    d = _day(raw.index)
    g = raw.groupby(d)
    out = pd.DataFrame({"oi": g["sum_open_interest"].last(),
                        "lg": np.log(raw["count_long_short_ratio"].where(raw["count_long_short_ratio"] > 0)).groupby(d).mean(),
                        "lta": np.log(raw["count_toptrader_long_short_ratio"].where(raw["count_toptrader_long_short_ratio"] > 0)).groupby(d).mean(),
                        "ltp": np.log(raw["sum_toptrader_long_short_ratio"].where(raw["sum_toptrader_long_short_ratio"] > 0)).groupby(d).mean()})
    out.index = out.index + pd.Timedelta(days=1)
    return out


def _daily_dvol(raw: pd.DataFrame) -> pd.Series:
    """log DVOL close of bar D (covers day D); label moved forward by one extra day (same convention as vol_regime)."""
    s = np.log(raw["close"].astype(float).where(raw["close"] > 0))
    s.index = _day(s.index) + pd.Timedelta(days=1)
    return s[~s.index.duplicated(keep="last")]


# ---------------------------------------------------------------------------------------------------------------------
# feature engine on the consecutive daily calendar `fi`
# ---------------------------------------------------------------------------------------------------------------------
def _mp(w: int) -> int:
    return max(1, int(math.ceil(0.8 * w)))


def _rmean(y: pd.Series, n: int) -> pd.Series:
    return y.rolling(n, min_periods=_mp(n)).mean()


def _z(y: pd.Series, L: int) -> pd.Series:
    mu = y.rolling(L, min_periods=_mp(L)).mean()
    sd = y.rolling(L, min_periods=_mp(L)).std()
    return ((y - mu) / sd.where(sd > 1e-12)).replace([np.inf, -np.inf], np.nan)


def _rank(y: pd.Series, L: int) -> pd.Series:
    v = y.to_numpy(float)
    pad = np.concatenate([np.full(L - 1, np.nan), v])
    win = sliding_window_view(pad, L)
    cnt = np.isfinite(win).sum(axis=1)
    with np.errstate(invalid="ignore"):
        le = (win <= v[:, None]).sum(axis=1)
    out = np.where((cnt >= _mp(L)) & np.isfinite(v), le / np.maximum(cnt, 1), np.nan)
    return pd.Series(out, index=y.index)


class _Ctx:
    """Daily raw series of one asset on `fi` plus memoised features. Row D uses rows <= D of the (already lag-labelled) raw series."""

    def __init__(self, fi: pd.DatetimeIndex, close: Optional[pd.Series], raw: Dict[str, pd.Series], mkt: Optional[Callable] = None):
        self.fi = fi
        self.raw = raw
        self.mkt = mkt
        self._m: Dict = {}
        self.close = None if close is None else close.astype(float)
        if self.close is not None:
            sma = self.close.rolling(100, min_periods=100).mean()
            g = (self.close > sma).astype(float).where(self.close.notna() & sma.notna())
            self.gate_sma100 = g.reindex(fi)
            self.px_shift = self.close.reindex(fi).shift(1)      # price of the day the lag-labelled metrics refer to
        else:
            self.gate_sma100 = pd.Series(np.nan, index=fi)
            self.px_shift = pd.Series(np.nan, index=fi)

    def memo(self, key, fn):
        if key not in self._m:
            self._m[key] = fn()
        return self._m[key]

    def has(self, k: str) -> bool:
        s = self.raw.get(k)
        return s is not None and int(s.notna().sum()) > 0

    def lvl(self, n):                                  # annualised % funding
        return self.memo(("lvl", n), lambda: _rmean(self.raw["f"], n) * 36500.0)

    def x(self, s: Dict) -> pd.Series:
        k, n, m, L = s["x"], s["n"], s["m"], s["L"]
        r = self.raw
        if k == "f_level":
            return self.lvl(n)
        if k == "f_z":
            return self.memo((k, n, L), lambda: _z(self.lvl(n), L))
        if k == "f_rank":
            return self.memo((k, n, L), lambda: _rank(self.lvl(n), L))
        if k == "f_chg":
            return self.memo((k, n, m), lambda: self.lvl(n) - self.lvl(m))
        if k == "p_z":
            return self.memo((k, n, L), lambda: _z(_rmean(r["p"], n), L))
        if k == "t_z":
            return self.memo((k, n, L), lambda: _z(_rmean(r["t"], n), L))
        if k == "oi_chgz":
            return self.memo((k, n, L), lambda: _z(self.oi_chg(n), L))
        if k == "oi_levz":
            return self.memo((k, n, L), lambda: _z(_rmean(np.log(r["oi"].where(r["oi"] > 0)), n), L))
        if k in ("ls_g_z", "ls_ta_z", "ls_tp_z"):
            key = {"ls_g_z": "lg", "ls_ta_z": "lta", "ls_tp_z": "ltp"}[k]
            return self.memo((k, n, L), lambda: _z(_rmean(r[key], n), L))
        if k == "ls_sp_z":
            return self.memo((k, n, L), lambda: _z(_rmean(r["ltp"] - r["lg"], n), L))
        if k == "dv_z":
            return self.memo((k, n, L), lambda: _z(_rmean(r["dv"], n), L))
        if k == "dv_chgz":
            return self.memo((k, m, L), lambda: _z(r["dv"] - r["dv"].shift(m), L))
        if k == "mkt_fz":
            return self.memo((k, n, L), lambda: self.mkt(n, L))
        raise KeyError(k)

    def oi_chg(self, n):
        return self.memo(("oichg", n), lambda: self.raw["oi"] / self.raw["oi"].shift(n) - 1.0)


def _rule(x: np.ndarray, tail: str, thr: float, act: str, is_rank: bool) -> np.ndarray:
    valid = np.isfinite(x)
    with np.errstate(invalid="ignore"):
        if tail == "above":
            c = (x >= thr) if is_rank else (x > thr)
        else:
            c = (x <= thr) if is_rank else (x < thr)
    s = c if act == "long_when" else ~c
    return np.where(valid, s.astype(float), np.nan)


def _signals(ctx: _Ctx, specs: List[Dict]) -> np.ndarray:
    """(len(fi), nspec) signal at label D (NaN = undefined). No lag applied here (done by `_lag`)."""
    fi = ctx.fi
    T = len(fi)
    out = np.full((T, len(specs)), np.nan)
    cache: Dict = {}
    for j, s in enumerate(specs):
        key = tuple((k, s[k]) for k in _KEYS if k != "gate")
        base_sig = cache.get(key)
        if base_sig is None:
            k = s["x"]
            if k == "oi_quad":
                n, mask = s["n"], s["mask"]
                pc = (ctx.px_shift / ctx.px_shift.shift(n) - 1.0).to_numpy()
                oc = ctx.oi_chg(n).to_numpy()
                valid = np.isfinite(pc) & np.isfinite(oc)
                bit = np.where(pc > 0, np.where(oc > 0, 1, 2), np.where(oc > 0, 4, 8))
                base_sig = np.where(valid, ((bit & mask) > 0).astype(float), np.nan)
            elif k in ("crowd", "capit"):
                fz = ctx.x(_spec(x="f_z", n=s["n"], L=s["L"])).to_numpy()
                oz = _z(ctx.oi_chg(s["m"]), s["L"]).to_numpy()
                valid = np.isfinite(fz) & np.isfinite(oz)
                with np.errstate(invalid="ignore"):
                    c = (fz > s["a"]) & (oz > s["b"]) if k == "crowd" else (fz < -s["a"]) & (oz < -s["b"])
                sg = c if s["act"] == "long_when" else ~c
                base_sig = np.where(valid, sg.astype(float), np.nan)
            else:
                base_sig = _rule(ctx.x(s).to_numpy(), s["tail"], s["thr"], s["act"], k in RANK_X)
            cache[key] = base_sig
        if s["gate"] == "sma100":
            out[:, j] = base_sig * ctx.gate_sma100.to_numpy()
        else:
            out[:, j] = base_sig
    return out


def _lag(S: np.ndarray) -> np.ndarray:
    """Held weights: signal of label D applies to day D+1. NaN => 0."""
    S = np.nan_to_num(S, nan=0.0)
    return np.vstack([np.zeros((1, S.shape[1])), S[:-1]])


# ---------------------------------------------------------------------------------------------------------------------
# data access
# ---------------------------------------------------------------------------------------------------------------------
Loader = Callable[[str, str, SearchData], Optional[pd.DataFrame]]


def _disk_loader(kind: str, key: str, data: SearchData) -> Optional[pd.DataFrame]:
    from ...datasets import derivatives as D
    series, sym = {"funding": ("binance_um_funding", key + "USDT"), "premium": ("binance_um_premiumIndexKlines_1d", key + "USDT"),
                   "klines": ("binance_um_klines_1d", key + "USDT"), "metrics": ("binance_um_metrics_5m", key + "USDT"),
                   "dvol": ("deribit_dvol_1d", key)}[kind]
    try:
        df = D.load_series(series, sym)
    except FileNotFoundError:
        return None
    return data.truncate(df.sort_index())


class _Run:
    """Per-call state: feature calendar, raw daily series and contexts (memoised)."""

    def __init__(self, data: SearchData, loader: Loader):
        self.data, self.loader = data, loader
        ends = [d.index.max() for d in data.ohlcv.values() if len(d)]
        self.end = max(ends).normalize() if ends else FI_START
        self.fi = pd.date_range(FI_START, self.end, freq="1D", tz="UTC")
        self._raw: Dict = {}
        self._ctx: Dict = {}
        self._mkt: Dict = {}

    def _get(self, kind: str, key: str, proc):
        k = (kind, key)
        if k not in self._raw:
            df = self.loader(kind, key, self.data)
            if df is None or len(df) == 0:
                self._raw[k] = None
            else:
                df = self.data.truncate(df.sort_index())
                self._raw[k] = proc(df) if len(df) else None
        return self._raw[k]

    def _on_fi(self, s) -> pd.Series:
        if s is None:
            return pd.Series(np.nan, index=self.fi)
        s = s[~s.index.duplicated(keep="last")]
        return s.reindex(self.fi)

    def funding(self, a: str) -> pd.Series:
        return self._on_fi(self._get("funding", a, _daily_funding))

    def mkt_fz(self, n: int, L: int) -> pd.Series:
        k = (n, L)
        if k not in self._mkt:
            zs = pd.concat([_z(_rmean(self.funding(a), n) * 36500.0, L) for a in FUND_ASSETS], axis=1)
            cnt = zs.notna().sum(axis=1)
            self._mkt[k] = zs.mean(axis=1).where(cnt >= 3)
        return self._mkt[k]

    def ctx(self, asset: str) -> _Ctx:
        if asset in self._ctx:
            return self._ctx[asset]
        raw: Dict[str, pd.Series] = {"f": self.funding(asset)}
        raw["p"] = self._on_fi(self._get("premium", asset, _daily_premium))
        raw["t"] = self._on_fi(self._get("klines", asset, _daily_taker))
        if asset in PRIMARY:
            met = self._get("metrics", asset, _daily_metrics)
            for k in ("oi", "lg", "lta", "ltp"):
                raw[k] = self._on_fi(None if met is None else met[k])
            raw["dv"] = self._on_fi(self._get("dvol", asset, _daily_dvol))
        close = self.data.ohlcv[asset]["close"] if asset in self.data.ohlcv else None
        c = _Ctx(self.fi, close, raw, mkt=self.mkt_fz)
        self._ctx[asset] = c
        return c


_NEEDS = {"F": ["f"], "P": ["p"], "T": ["t"], "O": ["oi"], "L": ["lg", "lta", "ltp"], "D": ["dv"], "C": ["f", "oi"], "M": ["f"]}


def _block_weights(run: _Run, asset: str, group: str, specs: List[Dict]) -> Optional[pd.DataFrame]:
    """Held weights of one (asset, group) on the asset's own daily index; None if the asset or the needed data are absent."""
    if asset not in run.data.ohlcv or len(run.data.ohlcv[asset]) < 2:
        return None
    ctx = run.ctx(asset)
    if group == "M":
        if int(run.mkt_fz(1, 30).notna().sum()) == 0:
            return None
    elif not all(ctx.has(k) for k in _NEEDS[group]):
        return None
    W = _lag(_signals(ctx, specs))
    idx = run.data.ohlcv[asset].index
    return pd.DataFrame(W, index=run.fi).reindex(idx).fillna(0.0)


def _to_cal(W: pd.DataFrame, close: pd.Series):
    cal = search_calendar()
    Wc = W.reindex(cal).fillna(0.0).to_numpy()
    r = close.astype(float).pct_change(fill_method=None).reindex(cal)
    avail = r.notna().to_numpy()
    G = Wc * np.nan_to_num(r.to_numpy())[:, None]
    G[~avail] = np.nan
    TO = np.abs(np.diff(np.vstack([np.zeros((1, Wc.shape[1])), Wc]), axis=0))
    return dict(G=G, TO=TO, EX=np.abs(Wc))


class DerivsSignalsFamily(Family):
    name = FAMILY_NAME
    seed = 20231231
    description = "derivatives-as-signal (funding, premium, taker, OI, long/short, DVOL, composites, market funding) on spot long/flat, daily"

    def __init__(self, loader: Optional[Loader] = None):
        self.loader = loader or _disk_loader

    def generate(self, data: SearchData) -> TrialSet:
        cal = search_calendar()
        T, N = len(cal), PLANNED_N
        G = np.zeros((T, N)); TO = np.zeros((T, N)); EX = np.zeros((T, N))
        missing = np.zeros(N, dtype=bool)
        run = _Run(data, self.loader)
        legs: Dict[Tuple, Optional[dict]] = {}

        def leg(asset, group, specs):
            k = (asset, group, tuple(s["gate"] for s in specs[:2]), len(specs))
            if k not in legs:
                W = _block_weights(run, asset, group, specs)
                legs[k] = None if W is None else _to_cal(W, data.ohlcv[asset]["close"])
            return legs[k]

        for b, off in zip(BLOCKS, OFFSETS):
            sl = slice(off, off + len(b["specs"]))
            if b["scope"] == "single":
                res = leg(b["asset"], b["group"], b["specs"])
                if res is None:
                    missing[sl] = True
                else:
                    G[:, sl], TO[:, sl], EX[:, sl] = res["G"], res["TO"], res["EX"]
            else:                                              # basket: exact linear aggregation of the legs, missing leg = cash
                got = 0
                for a in BASKET:
                    res = leg(a, b["group"], b["specs"])
                    if res is None:
                        continue
                    got += 1
                    G[:, sl] += np.nan_to_num(res["G"]) / len(BASKET)
                    TO[:, sl] += res["TO"] / len(BASKET)
                    EX[:, sl] += res["EX"] / len(BASKET)
                missing[sl] = got == 0
            if b["scope"] == "basket":                         # free memory: legs of a group are not reused after its basket
                for k in [k for k in legs if k[1] == b["group"]]:
                    legs.pop(k, None)
            elif b["group"] in ("O", "L", "D", "C", "M"):
                for k in [k for k in legs if k[0] == b["asset"] and k[1] == b["group"]]:
                    legs.pop(k, None)
        never = EX.max(axis=0) <= 1e-12
        failed = missing | never
        G = np.where(missing[None, :], np.nan, G)
        return TrialSet.from_gross(self.name, G, TO, EX, [dict(c) for c in catalog()], cal, seed=self.seed, failed=failed)

    def weights_for(self, data: SearchData, config_id: str) -> pd.DataFrame:
        i = int(config_id.split(":")[1])
        bi = max(k for k, o in enumerate(OFFSETS) if o <= i)
        b, j = BLOCKS[bi], i - OFFSETS[bi]
        out = pd.DataFrame(0.0, index=data.close.index, columns=data.close.columns)
        run = _Run(data, self.loader)
        legs = [b["asset"]] if b["scope"] == "single" else BASKET
        scale = 1.0 if b["scope"] == "single" else 1.0 / len(BASKET)
        for a in legs:
            W = _block_weights(run, a, b["group"], b["specs"])
            if W is None:
                continue
            out[a] = W.iloc[:, j].reindex(out.index).fillna(0.0) * scale
        return out


FAMILY = DerivsSignalsFamily()


def get_family() -> Family:
    return FAMILY
