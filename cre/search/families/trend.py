"""Family `trend`: long/flat trend and breakout rules (MA crossovers, price-vs-MA with hysteresis, Donchian, EWMAC,
Supertrend, ATR channels, TSMOM sign) on single assets and an equal-weight basket, daily and hourly bars.

Pre-registration: experiments/prereg/search_trend.md (grid fixed there; planned N = 9831; no additions without an amendment).

Conventions (cre/search/base.py): weights[t] is HELD over bar t and decided with rows <= t-1 (one-bar lag). Hourly P&L is summed
over the 24 bars of each day, hourly turnover is summed over the bars (every intraday switch pays Firi costs). Net = gross -
turnover * 0.0090 (done by TrialSet). Nothing is ranked or selected here.
"""
from __future__ import annotations

from typing import Callable, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from .. import base
from ..base import Family, SearchData, TrialSet, search_calendar

FAMILY_NAME = "trend"
DAILY_ASSETS = list(base.DEFAULT_ASSETS)                      # 20 assets
HOURLY_ASSETS = ["BTC", "ETH", "BNB", "XRP", "ADA", "LTC", "SOL"]  # 7 majors with a 1h file
BASKET = ["BTC", "ETH", "BNB", "XRP", "ADA", "LTC", "SOL"]    # B7, equal weight 1/7
BASKET_NAME = "B7"

BANDS = [0.0, 0.01, 0.02, 0.05, 0.10]
EXIT_FRACS = [0.25, 0.5, 1.0]
RATIOS = [2, 4]
EWMAC_MODES = ["binary", "cont1", "cont3"]
MULTS = [1.0, 1.5, 2.0, 3.0, 4.0, 5.0]
KS = [0.5, 1.0, 2.0, 3.0]
MAS = ["sma", "ema"]

GRIDS = {
    "1d": dict(
        bpd=1,
        cross_fast=[3, 5, 10, 20, 30, 50, 75, 100], cross_slow=[10, 20, 30, 50, 75, 100, 150, 200, 300],
        price_n=[10, 20, 30, 50, 75, 100, 150, 200, 300],
        donch_n=[5, 10, 20, 30, 40, 50, 75, 100, 150, 200, 300],
        ewmac_fast=[2, 4, 8, 16, 32, 64], ewmac_sigma_span=32,
        st_n=[7, 10, 14, 20, 30, 50],
        atrc_n=[20, 50, 100, 200], atrc_atr=14,
        tsmom_n=[5, 10, 20, 30, 60, 90, 120, 180, 250, 365],
    ),
    "1h": dict(
        bpd=24,
        cross_fast=[6, 12, 24, 48, 96, 168, 336, 720], cross_slow=[24, 48, 96, 168, 336, 720, 1440, 2160, 4800],
        price_n=[24, 48, 96, 168, 336, 720, 1440, 2160, 4800],
        donch_n=[12, 24, 48, 96, 168, 336, 720, 1440, 2160, 4800, 7200],
        ewmac_fast=[12, 24, 48, 96, 192, 384], ewmac_sigma_span=768,
        st_n=[24, 48, 96, 168, 336, 720],
        atrc_n=[48, 168, 720, 2400], atrc_atr=336,
        tsmom_n=[24, 48, 72, 168, 336, 720, 1440, 2160, 4320, 8760],
    ),
}
_KEYS = ("model", "ma", "fast", "slow", "n", "band", "exit_frac", "ratio", "mode", "atr_n", "mult", "k")


def _spec(**kw) -> Dict:
    d = {k: None for k in _KEYS}
    d.update(kw)
    return d


def specs(interval: str) -> List[Dict]:
    """The 339 rule specifications of one (asset, interval), in the fixed order of the pre-registration table."""
    g = GRIDS[interval]
    out: List[Dict] = []
    for ma in MAS:
        for f in g["cross_fast"]:
            for s in g["cross_slow"]:
                if f < s:
                    out.append(_spec(model="ma_cross", ma=ma, fast=f, slow=s))
    for ma in MAS:
        for n in g["price_n"]:
            for b in BANDS:
                out.append(_spec(model="price_ma", ma=ma, n=n, band=b))
    for n in g["donch_n"]:
        for fr in EXIT_FRACS:
            out.append(_spec(model="donchian", n=n, exit_frac=fr))
    for f in g["ewmac_fast"]:
        for r in RATIOS:
            for m in EWMAC_MODES:
                out.append(_spec(model="ewmac", fast=f, slow=f * r, ratio=r, mode=m))
    for n in g["st_n"]:
        for m in MULTS:
            out.append(_spec(model="supertrend", atr_n=n, mult=m))
    for ma in MAS:
        for n in g["atrc_n"]:
            for k in KS:
                out.append(_spec(model="atr_channel", ma=ma, n=n, k=k))
    for n in g["tsmom_n"]:
        out.append(_spec(model="tsmom", n=n))
    return out


N_PER = len(specs("1d"))
assert N_PER == 339 and len(specs("1h")) == 339


def catalog() -> List[Dict]:
    """All configurations in id order: daily single, daily basket, hourly single, hourly basket (data-independent)."""
    out: List[Dict] = []
    for interval, assets in (("1d", DAILY_ASSETS), ("1h", HOURLY_ASSETS)):
        sp = specs(interval)
        for a in assets:
            out += [dict(interval=interval, scope="single", asset=a, **s) for s in sp]
        out += [dict(interval=interval, scope="basket", asset=BASKET_NAME, **s) for s in sp]
    return out


PLANNED_N = len(DAILY_ASSETS) * N_PER + N_PER + len(HOURLY_ASSETS) * N_PER + N_PER
assert PLANNED_N == 9831


# ---------------------------------------------------------------------------------------------------------------------
# signals
# ---------------------------------------------------------------------------------------------------------------------
def _hyst(enter: np.ndarray, exit_: np.ndarray) -> np.ndarray:
    """State machine over rows: 1 after `enter`, 0 after `exit_`, else keep; starts flat; enter wins ties. (T,n) bool -> float."""
    T, n = enter.shape
    out = np.zeros((T, n), dtype=np.float64)
    s = np.zeros(n, dtype=bool)
    for t in range(T):
        s = (s & ~exit_[t]) | enter[t]
        out[t] = s
    return out


def _wilder_atr(h: pd.Series, l: pd.Series, c: pd.Series, n: int) -> pd.Series:
    pc = c.shift(1)
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1, skipna=True)
    tr = tr.where(~(h.isna() & l.isna() & c.isna()))
    return tr.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()


def _supertrend(hl2: np.ndarray, c: np.ndarray, atr: np.ndarray, mult: np.ndarray) -> np.ndarray:
    """Standard Supertrend (final bands, flip tested against the current final band). atr: (T,n) per column. Start flat (down)."""
    T, n = atr.shape
    out = np.zeros((T, n))
    fu = np.full(n, np.nan); fl = np.full(n, np.nan)
    trend = np.zeros(n, dtype=np.int8)  # 0 undefined, -1 down (flat), 1 up (long)
    for t in range(T):
        valid = ~np.isnan(atr[t])
        ub = hl2[t] + mult * atr[t]; lb = hl2[t] - mult * atr[t]
        if t > 0:
            pc = c[t - 1]
            fu = np.where((ub < fu) | (pc > fu) | np.isnan(fu), ub, fu)
            fl = np.where((lb > fl) | (pc < fl) | np.isnan(fl), lb, fl)
        else:
            fu, fl = ub, lb
        trend = np.where((trend == 0) & valid, -1, trend).astype(np.int8)
        up = (trend == -1) & (c[t] > fu)
        dn = (trend == 1) & (c[t] < fl)
        trend = np.where(up, 1, np.where(dn, -1, trend)).astype(np.int8)
        out[t] = trend == 1
    return out


def signal_matrix(c: pd.Series, h: pd.Series, l: pd.Series, interval: str) -> np.ndarray:
    """Un-lagged signals/weights in [0,1], shape (T, 339), column order = specs(interval). NaN where undefined (=> flat)."""
    g = GRIDS[interval]
    sp = specs(interval)
    bpd = g["bpd"]
    cv = c.to_numpy(dtype=float)
    T = len(c)
    cache: Dict[Tuple[str, int], np.ndarray] = {}

    def ma(kind: str, n: int) -> np.ndarray:
        key = (kind, n)
        if key not in cache:
            cache[key] = (c.rolling(n).mean() if kind == "sma" else c.ewm(span=n, adjust=False, min_periods=n).mean()).to_numpy()
        return cache[key]

    S = np.full((T, len(sp)), np.nan)
    idx = {m: [i for i, s in enumerate(sp) if s["model"] == m] for m in
           ("ma_cross", "price_ma", "donchian", "ewmac", "supertrend", "atr_channel", "tsmom")}

    for i in idx["ma_cross"]:
        s = sp[i]
        a, b = ma(s["ma"], s["fast"]), ma(s["ma"], s["slow"])
        with np.errstate(invalid="ignore"):
            S[:, i] = np.where(np.isnan(a) | np.isnan(b), np.nan, (a > b).astype(float))

    cols = idx["price_ma"]
    if cols:
        M = np.column_stack([ma(sp[i]["ma"], sp[i]["n"]) for i in cols])
        B = np.array([sp[i]["band"] for i in cols])[None, :]
        with np.errstate(invalid="ignore"):
            S[:, cols] = _hyst(cv[:, None] > M * (1 + B), cv[:, None] < M * (1 - B))

    cols = idx["donchian"]
    if cols:
        hu, lo = h.fillna(c), l.fillna(c)
        en, ex = [], []
        mx: Dict[int, np.ndarray] = {}; mn: Dict[int, np.ndarray] = {}
        for i in cols:
            n = sp[i]["n"]; m = max(2, int(round(n * sp[i]["exit_frac"])))
            if n not in mx:
                mx[n] = hu.rolling(n).max().shift(1).to_numpy()
            if m not in mn:
                mn[m] = lo.rolling(m).min().shift(1).to_numpy()
            en.append(mx[n]); ex.append(mn[m])
        with np.errstate(invalid="ignore"):
            S[:, cols] = _hyst(cv[:, None] > np.column_stack(en), cv[:, None] < np.column_stack(ex))

    ret = c.pct_change(fill_method=None)
    sig = ret.ewm(span=g["ewmac_sigma_span"], adjust=False, min_periods=g["ewmac_sigma_span"]).std().to_numpy() * np.sqrt(bpd)
    for i in idx["ewmac"]:
        s = sp[i]
        raw = (ma("ema", s["fast"]) - ma("ema", s["slow"])) / (cv * sig)
        if s["mode"] == "binary":
            w = np.where(np.isnan(raw), np.nan, (raw > 0).astype(float))
        elif s["mode"] == "cont1":
            w = np.clip(raw, 0.0, 1.0)
        else:
            w = np.clip(raw / 3.0, 0.0, 1.0)
        S[:, i] = w

    cols = idx["supertrend"]
    if cols:
        hl2 = ((h.fillna(c) + l.fillna(c)) / 2.0).to_numpy()
        atrs: Dict[int, np.ndarray] = {}
        for i in cols:
            n = sp[i]["atr_n"]
            if n not in atrs:
                atrs[n] = _wilder_atr(h.fillna(c), l.fillna(c), c, n).to_numpy()
        A = np.column_stack([atrs[sp[i]["atr_n"]] for i in cols])
        mult = np.array([sp[i]["mult"] for i in cols], dtype=float)
        with np.errstate(invalid="ignore"):
            S[:, cols] = _supertrend(np.repeat(hl2[:, None], len(cols), axis=1), np.repeat(cv[:, None], len(cols), axis=1), A, mult)[:, :]

    cols = idx["atr_channel"]
    if cols:
        atr = _wilder_atr(h.fillna(c), l.fillna(c), c, g["atrc_atr"]).to_numpy()[:, None]
        M = np.column_stack([ma(sp[i]["ma"], sp[i]["n"]) for i in cols])
        K = np.array([sp[i]["k"] for i in cols])[None, :]
        with np.errstate(invalid="ignore"):
            S[:, cols] = _hyst(cv[:, None] > M + K * atr, cv[:, None] < M - K * atr)

    for i in idx["tsmom"]:
        n = sp[i]["n"]
        past = c.shift(n).to_numpy()
        with np.errstate(invalid="ignore", divide="ignore"):
            mom = cv / past - 1.0
        S[:, i] = np.where(np.isnan(mom), np.nan, (mom > 0).astype(float))
    return S


def lagged_weights(c: pd.Series, h: pd.Series, l: pd.Series, interval: str) -> np.ndarray:
    """Held weights: signal decided with rows <= t-1 applies to bar t. NaN => 0."""
    S = np.nan_to_num(signal_matrix(c, h, l, interval), nan=0.0)
    return np.vstack([np.zeros((1, S.shape[1])), S[:-1]])


# ---------------------------------------------------------------------------------------------------------------------
# data access
# ---------------------------------------------------------------------------------------------------------------------
def _default_hourly_loader(asset: str, data: SearchData) -> Optional[pd.DataFrame]:
    from ...datasets import spot_intraday as S
    try:
        df = S.load_binance(f"{asset}USDT", "1h")
    except FileNotFoundError:
        return None
    return data.truncate(df[["open", "high", "low", "close"]].sort_index())


def _bars(df: pd.DataFrame, freq: str) -> pd.DataFrame:
    """Complete bar grid (gaps forward-filled: zero return; high=low=previous close inside a gap)."""
    if freq != "1h":
        return df[["high", "low", "close"]]
    grid = pd.date_range(df.index[0], df.index[-1], freq="1h")
    c = df["close"].reindex(grid).ffill()
    h = df["high"].reindex(grid).fillna(c)
    l = df["low"].reindex(grid).fillna(c)
    return pd.DataFrame({"high": h, "low": l, "close": c})


class TrendFamily(Family):
    name = FAMILY_NAME
    seed = 20231231
    description = "MA crossover / price-vs-MA hysteresis / Donchian / EWMAC / Supertrend / ATR channel / TSMOM, long/flat, daily + hourly"

    def __init__(self, hourly_loader: Optional[Callable[[str, SearchData], Optional[pd.DataFrame]]] = None):
        self.hourly_loader = hourly_loader or _default_hourly_loader

    # -- per (asset, interval) block ------------------------------------------------------------------------------------
    def _block_daily(self, data: SearchData, asset: str, with_weights: bool = False):
        cal = search_calendar()
        if asset not in data.ohlcv:
            return None
        df = data.ohlcv[asset]
        c = df["close"]
        W = lagged_weights(c, df["high"].fillna(c), df["low"].fillna(c), "1d")
        Wc = pd.DataFrame(W, index=df.index).reindex(cal).fillna(0.0).to_numpy()
        r = c.pct_change(fill_method=None).reindex(cal)
        avail = r.notna().to_numpy()
        G = Wc * np.nan_to_num(r.to_numpy())[:, None]
        G[~avail] = np.nan
        TO = np.abs(np.diff(np.vstack([np.zeros((1, Wc.shape[1])), Wc]), axis=0))
        EX = np.abs(Wc)
        return dict(G=G, TO=TO, EX=EX)

    def _block_hourly(self, data: SearchData, asset: str):
        cal = search_calendar()
        raw = self.hourly_loader(asset, data)
        if raw is None or len(raw) == 0:
            return None
        raw = data.truncate(raw)
        b = _bars(raw, "1h")
        W = lagged_weights(b["close"], b["high"], b["low"], "1h")
        hcal = pd.date_range(cal[0], cal[-1] + pd.Timedelta(hours=23), freq="1h")
        Wc = pd.DataFrame(W, index=b.index).reindex(hcal).fillna(0.0).to_numpy()
        r = b["close"].pct_change(fill_method=None).reindex(hcal)
        rv = np.nan_to_num(r.to_numpy())
        Td = len(cal)
        gross_h = Wc * rv[:, None]
        G = gross_h.reshape(Td, 24, -1).sum(axis=1); del gross_h
        dW = np.abs(np.diff(np.vstack([np.zeros((1, Wc.shape[1])), Wc]), axis=0))
        TO = dW.reshape(Td, 24, -1).sum(axis=1); del dW
        EX = np.abs(Wc).reshape(Td, 24, -1).mean(axis=1)
        avail = b["close"].reindex(hcal).notna().to_numpy().reshape(Td, 24).any(axis=1)
        G[~avail] = np.nan
        return dict(G=G, TO=TO, EX=EX)

    # -- generation -------------------------------------------------------------------------------------------------------
    def generate(self, data: SearchData) -> TrialSet:
        cal = search_calendar()
        T = len(cal)
        cat = catalog()
        N = len(cat)
        assert N == PLANNED_N
        G = np.zeros((T, N)); TO = np.zeros((T, N)); EX = np.zeros((T, N))
        missing = np.zeros(N, dtype=bool)
        col = 0
        for interval, assets, block in (("1d", DAILY_ASSETS, self._block_daily), ("1h", HOURLY_ASSETS, self._block_hourly)):
            legs: Dict[str, Optional[dict]] = {}
            for a in assets:
                res = block(data, a)
                legs[a] = res
                sl = slice(col, col + N_PER)
                if res is None:
                    missing[sl] = True
                else:
                    G[:, sl], TO[:, sl], EX[:, sl] = res["G"], res["TO"], res["EX"]
                col += N_PER
            # basket: exact linear aggregation of the legs (turnover is a sum over assets), missing leg = cash
            sl = slice(col, col + N_PER)
            for a in BASKET:
                res = legs.get(a)
                if res is None:
                    continue
                G[:, sl] += np.nan_to_num(res["G"]) / len(BASKET)
                TO[:, sl] += res["TO"] / len(BASKET)
                EX[:, sl] += res["EX"] / len(BASKET)
            missing[sl] = all(legs.get(a) is None for a in BASKET)
            col += N_PER
        assert col == N
        never = EX.max(axis=0) <= 1e-12
        # declared: failed = the data of the asset is absent, or the config never took a position (it stays as a flat column)
        failed = missing | never
        # NaN gross marks days without price data (counted in meta.n_nan_filled); zero-fill happens in TrialSet
        G = np.where(missing[None, :], np.nan, G)
        params = [dict(c) for c in cat]
        return TrialSet.from_gross(self.name, G, TO, EX, params, cal, seed=self.seed, failed=failed)

    # -- weights for the TEST/tax phase (daily configs only) ------------------------------------------------------------
    def weights_for(self, data: SearchData, config_id: str) -> pd.DataFrame:
        i = int(config_id.split(":")[1])
        cfg = catalog()[i]
        if cfg["interval"] != "1d":
            raise NotImplementedError("trend: weights_for is implemented for daily configs only (declared in the prereg)")
        j = specs("1d").index({k: cfg[k] for k in _KEYS})
        cols = data.close.columns
        out = pd.DataFrame(0.0, index=data.close.index, columns=cols)
        legs = BASKET if cfg["scope"] == "basket" else [cfg["asset"]]
        scale = 1.0 / len(BASKET) if cfg["scope"] == "basket" else 1.0
        for a in legs:
            if a not in data.ohlcv:
                continue
            df = data.ohlcv[a]
            c = df["close"]
            W = lagged_weights(c, df["high"].fillna(c), df["low"].fillna(c), "1d")[:, j]
            out[a] = pd.Series(W, index=df.index).reindex(out.index).fillna(0.0) * scale
        return out


FAMILY = TrendFamily()


def get_family() -> Family:
    return FAMILY
