"""Search family `mean_reversion`: RSI / z-score / Bollinger / OU-filtered z-score / short-term reversal / IBS / down-streak dip buying
with mean-reversion exits, time stops, price stops and (daily/hourly) limit-order entries with a trade-through + fill-probability rule.

Pre-registered in experiments/prereg/search_mean_reversion.md (exact grids, definitions, rationale; planned N = 13419).
Long/flat spot, one position per book in {0,1}; 3 asset labels (BTC, ETH, EW8 = mean of 8 single-asset books); intervals 1d and 1h.
Every config is a trial; nothing is dropped. The config set is data-independent (never depends on data length).

Timing: the decision at the close of bar t-1 uses rows <= t-1; the position held over bar t is that decision. The state machine runs from
LOOP_START (2017-01-01) so its state does not depend on the data end; rows before 2018-01-01 are cropped BEFORE turnover (entry from cash).
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from .. import base
from ..base import Family, SearchData, TrialSet

FAMILY_NAME = "mean_reversion"
LOOP_START = pd.Timestamp("2017-01-01", tz="UTC")
ASSETS: Tuple[str, ...] = ("BTC", "ETH", "BNB", "XRP", "ADA", "LTC", "DOGE", "LINK")
BASKET = "EW8"
ASSET_LABELS: Tuple[str, ...] = ("BTC", "ETH", BASKET)
FILL_PROB = 0.5                                              # queue / partial-fill haircut for limit orders (ASSUMPTION)
PLANNED_N = 13419


# ---------------------------------------------------------------------------------------------------------------------
# grids (data independent)
# ---------------------------------------------------------------------------------------------------------------------
def _sig(model, n=0, k=0.0, theta=0.0, m=0) -> Dict[str, Any]:
    return dict(model=model, n=int(n), k=float(k), theta=float(theta), m=int(m))


def signal_specs(interval: str) -> List[Dict[str, Any]]:
    """The 71 entry signals of one interval (windows in bars)."""
    d = interval == "1d"
    out: List[Dict[str, Any]] = []
    for n in ([2, 3, 5, 7, 14] if d else [6, 14, 24, 48, 72]):
        for th in (10, 20, 30):
            out.append(_sig("rsi", n=n, theta=th))
    for n in ([5, 10, 20, 50] if d else [12, 24, 72, 168]):
        for k in (1.0, 1.5, 2.0, 3.0):
            out.append(_sig("zscore", n=n, k=k))
    for n in ([10, 20, 50] if d else [24, 72, 168]):
        for k in (1.5, 2.0, 3.0):
            out.append(_sig("bollinger", n=n, k=k))
    for n in ([10, 20, 50] if d else [24, 72, 168]):
        for k in (1.0, 2.0):
            for m in (2, 4):
                out.append(_sig("ou", n=n, k=k, m=m))
    for n in ([1, 3, 5, 7] if d else [1, 6, 12, 24]):
        for k in (1.0, 2.0, 3.0):
            out.append(_sig("rev", n=n, k=k))
    for th in (0.1, 0.2, 0.3):
        out.append(_sig("ibs", theta=th))
    for m in ([2, 3, 4, 5] if d else [3, 4, 6, 8]):
        out.append(_sig("streak", m=m))
    return out


def exit_specs(interval: str) -> List[Tuple[str, int]]:
    if interval == "1d":
        return [("mean", 0), ("mean", 10), ("mean", 30), ("time", 1), ("time", 3), ("time", 5), ("time", 10)]
    return [("mean", 0), ("mean", 24), ("mean", 72), ("time", 4), ("time", 12), ("time", 24), ("time", 72)]


def variant_specs(interval: str) -> List[Dict[str, Any]]:
    """(filt, stop, lim) variants per signal and exit spec."""
    if interval == "1d":
        v = [dict(filt=f, stop=s, lim=0.0) for f in ("none", "sma") for s in (0.0, 0.10)]
        v += [dict(filt="none", stop=0.0, lim=d) for d in (0.01, 0.03)]
        return v
    v = [dict(filt=f, stop=0.0, lim=0.0) for f in ("none", "sma")]
    v += [dict(filt="none", stop=0.0, lim=0.005)]
    return v


def core_params(interval: str) -> List[Dict[str, Any]]:
    out = []
    for s in signal_specs(interval):
        for ex, hold in exit_specs(interval):
            for v in variant_specs(interval):
                out.append(dict(interval=interval, **s, exit=ex, hold=int(hold), **v))
    return out


INTERVALS = ("1d", "1h")


def all_params() -> List[Dict[str, Any]]:
    """13419 param dicts: interval, signal, exit, variant outer; asset label inner (data independent)."""
    out: List[Dict[str, Any]] = []
    for iv in INTERVALS:
        for c in core_params(iv):
            for a in ASSET_LABELS:
                out.append(dict(c, asset=a))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# signals (every value at bar t uses rows <= t only)
# ---------------------------------------------------------------------------------------------------------------------
def rsi_wilder(c: pd.Series, n: int) -> pd.Series:
    d = c.diff()
    up = d.clip(lower=0.0).where(d.notna())
    dn = (-d).clip(lower=0.0).where(d.notna())
    au = up.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    ad = dn.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    with np.errstate(divide="ignore", invalid="ignore"):
        rs = au / ad
        out = 100.0 - 100.0 / (1.0 + rs)
    out[(ad == 0) & (au > 0)] = 100.0
    return out


def zscore_log(c: pd.Series, n: int) -> pd.Series:
    x = np.log(c.where(c > 0))
    return (x - x.rolling(n, min_periods=n).mean()) / x.rolling(n, min_periods=n).std()


def ou_halflife_ok(c: pd.Series, n: int, m: int) -> pd.Series:
    """0 < phi < 1 and HL = -ln2/ln(phi) <= m*n, phi = OLS slope of x_t on x_{t-1} over the trailing 8n bars (incl. t)."""
    x = np.log(c.where(c > 0))
    x1 = x.shift(1)
    L = 8 * n
    cov = x.rolling(L, min_periods=L).cov(x1)
    var = x1.rolling(L, min_periods=L).var()
    with np.errstate(divide="ignore", invalid="ignore"):
        phi = cov / var
        hl = -np.log(2.0) / np.log(phi)
    ok = (phi > 0) & (phi < 1) & (hl <= m * n)
    return ok.fillna(False)


def compute_signals(c: pd.Series, h: pd.Series, l: pd.Series, interval: str,
                    specs: Optional[Sequence[Dict[str, Any]]] = None) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """E, X: (T, S) bool entry / mean-exit conditions known at the close of each bar; F: (T,) bool trend filter (c > SMA_F)."""
    specs = list(specs if specs is not None else signal_specs(interval))
    d = interval == "1d"
    V = 60 if d else 720
    F_n = 200 if d else 4800
    T = len(c)
    E = np.zeros((T, len(specs)), dtype=bool)
    X = np.zeros((T, len(specs)), dtype=bool)
    ret1 = c.pct_change(fill_method=None)
    sig_v = ret1.rolling(V, min_periods=V).std()
    cache: Dict[Any, Any] = {}

    def memo(key, fn):
        if key not in cache:
            cache[key] = fn()
        return cache[key]

    def b(s) -> np.ndarray:
        return np.asarray(s.fillna(False) if hasattr(s, "fillna") else s, dtype=bool)

    for j, s in enumerate(specs):
        mod, n, k, th, m = s["model"], s["n"], s["k"], s["theta"], s["m"]
        if mod == "rsi":
            r = memo(("rsi", n), lambda: rsi_wilder(c, n))
            E[:, j] = b(r < th); X[:, j] = b(r > 50.0)
        elif mod == "zscore":
            z = memo(("z", n), lambda: zscore_log(c, n))
            E[:, j] = b(z < -k); X[:, j] = b(z >= 0.0)
        elif mod == "bollinger":
            ma = memo(("ma", n), lambda: c.rolling(n, min_periods=n).mean())
            sd = memo(("sd", n), lambda: c.rolling(n, min_periods=n).std())
            E[:, j] = b(c < ma - k * sd); X[:, j] = b(c >= ma)
        elif mod == "ou":
            z = memo(("z", n), lambda: zscore_log(c, n))
            ok = memo(("ou", n, m), lambda: ou_halflife_ok(c, n, m))
            E[:, j] = b(z < -k) & b(ok); X[:, j] = b(z >= 0.0)
        elif mod == "rev":
            rn = c / c.shift(n) - 1.0
            E[:, j] = b(rn < -k * sig_v * np.sqrt(n)); X[:, j] = b(c >= c.shift(n))
        elif mod == "ibs":
            rng = h - l
            ibs = (c - l) / rng.where(rng > 0)
            E[:, j] = b(ibs < th); X[:, j] = b(c > h.shift(1))
        elif mod == "streak":
            down = (c < c.shift(1)).astype(float).where(c.notna() & c.shift(1).notna())
            E[:, j] = b(down.rolling(m, min_periods=m).sum() == m); X[:, j] = b(c > c.shift(1))
        else:
            raise ValueError(mod)
    F = b(c > c.rolling(F_n, min_periods=F_n).mean())
    # a signal is never active on a bar without a valid close
    ok_c = c.notna().to_numpy()
    E &= ok_c[:, None]
    return E, X, F


# ---------------------------------------------------------------------------------------------------------------------
# deterministic fill numbers
# ---------------------------------------------------------------------------------------------------------------------
def fill_uniform(index: pd.DatetimeIndex, asset: str, interval: str) -> np.ndarray:
    """u in [0,1) per bar from a splitmix64 hash of (asset, interval, bar timestamp); independent of the data end."""
    bar_ns = 86_400_000_000_000 if interval == "1d" else 3_600_000_000_000
    ns = index.tz_convert("UTC").tz_localize(None).astype("datetime64[ns]").asi8      # unit-independent nanoseconds
    ordv = (ns // bar_ns).astype(np.uint64)
    salt = np.uint64(base.stable_seed("mr_fill", asset, interval))
    with np.errstate(over="ignore"):
        z = ordv * np.uint64(0x9E3779B97F4A7C15) + salt
        z = (z ^ (z >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
        z = (z ^ (z >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
        z = z ^ (z >> np.uint64(31))
    return (z >> np.uint64(11)).astype(np.float64) / float(1 << 53)


# ---------------------------------------------------------------------------------------------------------------------
# state machine over bars for many configs at once
# ---------------------------------------------------------------------------------------------------------------------
def cfg_arrays(cores: Sequence[Dict[str, Any]], specs: Sequence[Dict[str, Any]]) -> Dict[str, np.ndarray]:
    keyidx = {tuple(sorted(s.items())): i for i, s in enumerate(specs)}
    sidx = np.array([keyidx[tuple(sorted({kk: c[kk] for kk in ("model", "n", "k", "theta", "m")}.items()))] for c in cores], dtype=np.int64)
    return dict(
        sidx=sidx,
        filt=np.array([c["filt"] == "sma" for c in cores], dtype=bool),
        is_time=np.array([c["exit"] == "time" for c in cores], dtype=bool),
        hold=np.array([c["hold"] for c in cores], dtype=np.int64),
        stop=np.array([c["stop"] for c in cores], dtype=float),
        lim=np.array([c["lim"] for c in cores], dtype=float),
    )


def simulate(c: np.ndarray, l: np.ndarray, u: np.ndarray, E: np.ndarray, X: np.ndarray, F: np.ndarray, cfg: Dict[str, np.ndarray],
             day_of_bar: np.ndarray, n_days: int, bars_per_day: int, keep_w: bool = False) -> Dict[str, np.ndarray]:
    """Run N configs over T bars. day_of_bar[t] = index of the kept day of bar t (-1 = warm-up, not recorded).
    The weight over bar t is decided with rows <= t-1. Returns per kept day: G (arithmetic sum of w*r), TO (sum |dw|), EX (mean w).
    The first recorded bar enters from cash (turnover = w)."""
    T = len(c)
    sidx, filt, is_time, hold, stop, lim = (cfg[k] for k in ("sidx", "filt", "is_time", "hold", "stop", "lim"))
    N = len(sidx)
    is_lim = lim > 0
    is_mkt = ~is_lim
    has_stop = stop > 0
    stopf = 1.0 - stop
    has_hold = hold > 0
    any_lim = bool(is_lim.any())
    pos = np.zeros(N, dtype=bool)
    ep = np.zeros(N)
    hb = np.zeros(N, dtype=np.int64)
    G = np.zeros((n_days, N)); TO = np.zeros((n_days, N)); EXs = np.zeros((n_days, N))
    Wp = np.zeros((T, N), dtype=np.float32) if keep_w else None
    first_rec = True
    inv_bpd = 1.0 / bars_per_day
    for t in range(1, T):
        c1 = c[t - 1]
        Et = E[t - 1][sidx] & (F[t - 1] | ~filt)
        Xt = X[t - 1][sidx]
        stay = pos
        if pos.any():
            ex = pos & ((~is_time & Xt) | (has_hold & (hb >= hold)) | (has_stop & (c1 <= ep * stopf)))
            stay = pos & ~ex
        enter = Et & ~pos
        mk = enter & is_mkt
        newpos = stay | mk
        fill = None
        if any_lim:
            le = enter & is_lim
            if le.any():
                Lp = c1 * (1.0 - lim)
                fill = le & (l[t] < Lp) & (u[t] < FILL_PROB)
                if fill.any():
                    newpos = newpos | fill
                    ep = np.where(fill, Lp, ep)
                else:
                    fill = None
        ep = np.where(mk, c1, ep)
        rt = c[t] / c1 - 1.0
        if not np.isfinite(rt):
            rt = 0.0
        g = newpos * rt
        if fill is not None:
            ct = c[t]
            if np.isfinite(ct):
                g = np.where(fill, ct / np.where(fill, ep, 1.0) - 1.0, g)
        hb = np.where(newpos, np.where(stay, hb + 1, 1), 0)
        d = day_of_bar[t]
        if d >= 0:
            w = newpos.astype(float)
            to = w if first_rec else (newpos != pos).astype(float)
            first_rec = False
            G[d] += g; TO[d] += to; EXs[d] += w * inv_bpd
        if keep_w:
            Wp[t] = newpos
        pos = newpos
    out = dict(G=G, TO=TO, EX=EXs)
    if keep_w:
        out["W"] = Wp
    return out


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


def _end_day(data: SearchData) -> pd.Timestamp:
    return data.close.index.max().normalize()


def _daily_calendar(data: SearchData) -> pd.DatetimeIndex:
    return pd.date_range(LOOP_START, _end_day(data), freq="1D", tz="UTC")


def _hourly_calendar(data: SearchData) -> pd.DatetimeIndex:
    return pd.date_range(LOOP_START, _end_day(data) + pd.Timedelta(hours=23), freq="1h", tz="UTC")


def _daily_bars(data: SearchData, a: str, cal: pd.DatetimeIndex) -> Optional[pd.DataFrame]:
    if a not in data.ohlcv:
        return None
    d = data.ohlcv[a].copy()
    d.index = d.index.normalize()
    d = d[~d.index.duplicated(keep="last")].sort_index()
    return d[["close", "high", "low"]].astype(float).reindex(cal)


def _hourly_bars(raw: Optional[pd.DataFrame], cal: pd.DatetimeIndex) -> Optional[pd.DataFrame]:
    """Complete hourly grid: close forward-filled between the first and last raw bar (zero return in a gap), high/low fall back to it."""
    if raw is None or len(raw) == 0:
        return None
    raw = raw.sort_index()
    raw = raw[~raw.index.duplicated(keep="last")]
    raw = raw.loc[raw.index <= cal[-1]]
    if len(raw) == 0:
        return None
    full = pd.date_range(raw.index[0], raw.index[-1], freq="1h")
    cl = raw["close"].astype(float).reindex(full).ffill()
    hi = raw["high"].astype(float).reindex(full).fillna(cl)
    lo = raw["low"].astype(float).reindex(full).fillna(cl)
    return pd.DataFrame({"close": cl, "high": hi, "low": lo}).reindex(cal)


def _day_map(cal: pd.DatetimeIndex) -> Tuple[np.ndarray, int]:
    """day_of_bar (-1 for bars before the analysis start) and the number of kept days."""
    days = (cal.normalize() - base.ANALYSIS_START).days.to_numpy()
    d = np.where(days >= 0, days, -1).astype(np.int64)
    return d, int(d.max()) + 1


class MeanReversionFamily(Family):
    name = FAMILY_NAME
    seed = 20231231
    description = "RSI / z-score / Bollinger / OU / reversal / IBS / streak dip buying, mean-reversion + time + price exits, market and limit entries; 1d and 1h"

    def __init__(self, hourly_loader: Optional[Callable[[str, SearchData], Optional[pd.DataFrame]]] = None):
        self.hourly_loader = hourly_loader or _default_hourly_loader

    # -- one book (one asset, one interval, many core configs) --------------------------------------------------------------
    def _book(self, interval: str, bars: Optional[pd.DataFrame], cal: pd.DatetimeIndex, asset: str,
              cores: Sequence[Dict[str, Any]], keep_w: bool = False) -> Dict[str, np.ndarray]:
        day_of_bar, n_days = _day_map(cal)
        bpd = 1 if interval == "1d" else 24
        specs = signal_specs(interval)
        if bars is None:
            z = np.zeros((n_days, len(cores)))
            out = dict(G=z, TO=z.copy(), EX=z.copy())
            if keep_w:
                out["W"] = np.zeros((len(cal), len(cores)), dtype=np.float32)
            return out
        E, X, F = compute_signals(bars["close"], bars["high"], bars["low"], interval, specs)
        cfg = cfg_arrays(cores, specs)
        u = fill_uniform(cal, asset, interval)
        return simulate(bars["close"].to_numpy(float), bars["low"].to_numpy(float), u, E, X, F, cfg, day_of_bar, n_days, bpd, keep_w=keep_w)

    def _bars_for(self, data: SearchData, interval: str, a: str, cal: pd.DatetimeIndex) -> Optional[pd.DataFrame]:
        if interval == "1d":
            return _daily_bars(data, a, cal)
        raw = self.hourly_loader(a, data)
        if raw is not None:
            raw = data.truncate(raw)
        return _hourly_bars(raw, cal)

    # -- generation ---------------------------------------------------------------------------------------------------------
    def generate(self, data: SearchData) -> TrialSet:
        params = all_params()
        assert len(params) == PLANNED_N
        end_day = _end_day(data)
        kept_idx = pd.date_range(base.ANALYSIS_START, end_day, freq="1D", tz="UTC")
        Td = len(kept_idx)
        blocks_G: List[np.ndarray] = []; blocks_TO: List[np.ndarray] = []; blocks_EX: List[np.ndarray] = []
        A = len(ASSET_LABELS)
        for interval in INTERVALS:
            cores = core_params(interval)
            M = len(cores)
            cal = _daily_calendar(data) if interval == "1d" else _hourly_calendar(data)
            books: Dict[str, Dict[str, np.ndarray]] = {}
            for a in ASSETS:
                bars = self._bars_for(data, interval, a, cal)
                books[a] = self._book(interval, bars, cal, a, cores)
            G = np.zeros((Td, M * A)); TO = np.zeros((Td, M * A)); EX = np.zeros((Td, M * A))
            for j, a in enumerate(ASSET_LABELS):
                if a == BASKET:
                    for k in ASSETS:
                        G[:, j::A] += books[k]["G"][:Td]; TO[:, j::A] += books[k]["TO"][:Td]; EX[:, j::A] += books[k]["EX"][:Td]
                    G[:, j::A] /= len(ASSETS); TO[:, j::A] /= len(ASSETS); EX[:, j::A] /= len(ASSETS)
                else:
                    G[:, j::A] = books[a]["G"][:Td]; TO[:, j::A] = books[a]["TO"][:Td]; EX[:, j::A] = books[a]["EX"][:Td]
            blocks_G.append(G); blocks_TO.append(TO); blocks_EX.append(EX)
            del books
        G = np.hstack(blocks_G); TO = np.hstack(blocks_TO); EX = np.hstack(blocks_EX)
        failed = (np.abs(EX).sum(axis=0) == 0)
        return TrialSet.from_gross(self.name, G, TO, EX, params, kept_idx, seed=self.seed, failed=failed)

    # -- weights for the TEST / tax phase (daily market configs only; declared in the prereg) ------------------------------------
    def weights_for(self, data: SearchData, config_id: str) -> pd.DataFrame:
        i = int(config_id.split(":")[1])
        p = all_params()[i]
        if p["interval"] != "1d" or p["lim"] > 0:
            raise NotImplementedError("mean_reversion: weights_for is implemented for DAILY MARKET configs only (declared in the prereg)")
        core = {k: v for k, v in p.items() if k != "asset"}
        cal = _daily_calendar(data)
        out = pd.DataFrame(0.0, index=cal, columns=list(data.close.columns))
        use = ASSETS if p["asset"] == BASKET else (p["asset"],)
        for a in use:
            if a not in data.ohlcv:
                continue
            bars = _daily_bars(data, a, cal)
            r = self._book("1d", bars, cal, a, [core], keep_w=True)
            w = r["W"][:, 0].astype(float)
            out[a] = w / len(ASSETS) if p["asset"] == BASKET else w
        return out


FAMILY = MeanReversionFamily()
