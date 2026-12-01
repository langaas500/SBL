"""Search family `calendar_flow`: hour-of-day, day-of-week/weekend, turn-of-month, month-of-year/quarter/halving/holiday, funding-time windows,
taker-buy-ratio / net taker imbalance / trade-size flow proxies, OBV and volume-surge rules, intraday (and 1-3 day) momentum vs reversal.

Pre-registered in experiments/prereg/search_calendar_flow.md (exact grids, definitions, rationale; planned N = 3411).
Long/flat spot, weights in {0,1} per book; 3 asset labels (BTC, ETH, EW6 = mean of 6 single-asset books). Two engines: DAILY (daily bars,
weights held over the UTC day) and HOURLY (Binance 1h bars, daily gross = compounded hourly path, turnover summed over the hours).
Every config is a trial; nothing is dropped. The config set is data independent (never depends on data length).

Timing: decisions use only the calendar (known in advance) or rows <= t-1 (daily: day t-1; hourly: bars closed before hour t).
Rows before 2018-01-01 (loop start 2017-01-01) are warm-up and are cropped BEFORE turnover (entry from cash on 2018-01-01).
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from .. import base
from ..base import Family, SearchData, TrialSet

FAMILY_NAME = "calendar_flow"
LOOP_START = pd.Timestamp("2017-01-01", tz="UTC")
ASSETS: Tuple[str, ...] = ("BTC", "ETH", "BNB", "XRP", "ADA", "LTC")
BASKET = "EW6"
ASSET_LABELS: Tuple[str, ...] = ("BTC", "ETH", BASKET)
HALVINGS = tuple(pd.Timestamp(x, tz="UTC") for x in ("2012-11-28", "2016-07-09", "2020-05-11"))   # only halvings dated <= 2023
PLANNED_N = 3411
PLANNED_CORES = 1137
SMA_FILTER_N = 200

HOURLY_MODELS = ("hod_in", "hod_out", "fund_all", "fund_00", "sess", "hmom")


# ---------------------------------------------------------------------------------------------------------------------
# grids (data independent)
# ---------------------------------------------------------------------------------------------------------------------
def _c(block, model, n=0, m=0, h=0, s=0, mask=0, thr=0.0, sign=0, filt="none") -> Dict[str, Any]:
    return dict(block=block, model=model, n=int(n), m=int(m), h=int(h), s=int(s), mask=int(mask), thr=float(thr),
                sign=int(sign), filt=filt)


def core_params() -> List[Dict[str, Any]]:
    """The 1137 core configurations (block order A, D, B, C, E, F, G, H)."""
    out: List[Dict[str, Any]] = []
    F2 = ("none", "sma200")
    for model in ("hod_in", "hod_out"):                                             # A: 336
        for s in range(0, 24, 2):
            for L in (1, 2, 3, 4, 6, 8, 12):
                for f in F2:
                    out.append(_c("A", model, s=s, h=L, filt=f))
    for model in ("fund_all", "fund_00"):                                           # D: 72
        for a in (-4, -2, -1, 0, 1, 2):
            for L in (1, 2, 4):
                for f in F2:
                    out.append(_c("D", model, s=a, h=L, filt=f))
    for mask in range(1, 128):                                                      # B: 254
        for f in F2:
            out.append(_c("B", "dow", mask=mask, filt=f))
    for model in ("tom_in", "tom_out"):                                             # C: 96
        for pre in (0, 1, 2, 3, 5):
            for post in (0, 1, 2, 3, 5):
                if pre == 0 and post == 0:
                    continue
                for f in F2:
                    out.append(_c("C", model, n=pre, m=post, filt=f))
    for n in (5, 10, 20, 50, 100):                                                  # E: 78
        for thr in (0.0, 0.5, 1.0):
            for sg in (1, -1):
                out.append(_c("E", "tbr_z", n=n, thr=thr, sign=sg))
    for n in (1, 3, 5, 10, 20, 50):
        for thr in (0.0, 0.01, 0.03):
            for sg in (1, -1):
                out.append(_c("E", "imb", n=n, thr=thr, sign=sg))
    for n in (10, 20, 50):
        for thr in (0.0, 1.0):
            for sg in (1, -1):
                out.append(_c("E", "tsz", n=n, thr=thr, sign=sg))
    for model in ("obv_up", "obv_confirm", "obv_bulldiv", "obv_nobear"):           # F: 79
        for n in (5, 10, 20, 50, 100):
            out.append(_c("F", model, n=n))
    for n in (10, 20, 50, 100, 200):
        out.append(_c("F", "obv_sma", n=n))
    for n in (10, 20, 50):
        for thr in (1.5, 2.0, 3.0):
            for sg in (1, -1):
                for h in (1, 3, 5):
                    out.append(_c("F", "vsurge", n=n, thr=thr, sign=sg, h=h))
    for s in (6, 8, 12, 16):                                                        # G: 114
        for h in (0, 4):
            for thr in (0.0, 0.01, 0.02):
                for sg in (1, -1):
                    out.append(_c("G", "sess", s=s, h=h, thr=thr, sign=sg))
    for m in (1, 3, 6, 12, 24, 48):
        for H in (1, 6):
            for thr in (0.0, 0.01):
                for sg in (1, -1):
                    out.append(_c("G", "hmom", n=m, h=H, thr=thr, sign=sg))
    for n in (1, 2, 3):
        for thr in (0.0, 0.02, 0.05):
            for sg in (1, -1):
                out.append(_c("G", "dmom", n=n, thr=thr, sign=sg))
    for model, rng_n in (("moy_in", range(1, 13)), ("moy_out", range(1, 13)), ("qtr_in", range(1, 5)), ("qtr_out", range(1, 5))):   # H: 108
        for n in rng_n:
            for f in F2:
                out.append(_c("H", model, n=n, filt=f))
    for a in (0, 3, 6, 12):
        for L in (3, 6, 12, 18):
            for f in F2:
                out.append(_c("H", "halv", n=a, m=L, filt=f))
    for model in ("hol_in", "hol_out"):
        for wid in (1, 2, 3):
            for f in F2:
                out.append(_c("H", model, n=wid, filt=f))
    return out


def is_hourly(core: Dict[str, Any]) -> bool:
    return core["model"] in HOURLY_MODELS


def all_params() -> List[Dict[str, Any]]:
    """3411 param dicts: core config outer, asset label inner (data independent)."""
    out: List[Dict[str, Any]] = []
    for c in core_params():
        for a in ASSET_LABELS:
            out.append(dict(c, asset=a))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# calendar helpers (pure functions of the date)
# ---------------------------------------------------------------------------------------------------------------------
def _days_since_halving(idx: pd.DatetimeIndex) -> np.ndarray:
    d = idx.normalize()
    out = np.full(len(d), np.nan)
    for h in HALVINGS:
        m = d >= h
        out[m] = (d[m] - h).days
    return out


def calendar_signal(core: Dict[str, Any], idx: pd.DatetimeIndex) -> np.ndarray:
    """bool (len(idx),): hold on the UTC day idx[t] (pure function of the date; blocks B, C, H)."""
    model, n, m = core["model"], core["n"], core["m"]
    if model == "dow":
        return ((core["mask"] >> idx.dayofweek.to_numpy()) & 1).astype(bool)
    dom = idx.day.to_numpy(); dim = idx.days_in_month.to_numpy(); mon = idx.month.to_numpy()
    if model in ("tom_in", "tom_out"):
        win = (dom > dim - n) | (dom <= m)
        return win if model == "tom_in" else ~win
    if model in ("moy_in", "moy_out"):
        win = mon == n
        return win if model == "moy_in" else ~win
    if model in ("qtr_in", "qtr_out"):
        win = ((mon - 1) // 3 + 1) == n
        return win if model == "qtr_in" else ~win
    if model == "halv":
        ds = _days_since_halving(idx)
        with np.errstate(invalid="ignore"):
            return (ds >= 30 * n) & (ds < 30 * (n + m))
    if model in ("hol_in", "hol_out"):
        dec = mon == 12; jan = mon == 1
        if n == 1:
            win = dec & (dom >= 24)
        elif n == 2:
            win = (dec & (dom >= 24)) | (jan & (dom <= 2))
        elif n == 3:
            win = (dec & (dom >= 15)) | (jan & (dom <= 5))
        else:
            raise ValueError(n)
        return win if model == "hol_in" else ~win
    raise ValueError(model)


def hour_pattern(core: Dict[str, Any]) -> np.ndarray:
    """bool (24,): hold in the bar opening at that UTC hour (blocks A, D)."""
    hod = np.arange(24)
    model, s, L = core["model"], core["s"], core["h"]
    if model in ("hod_in", "hod_out"):
        win = ((hod - s) % 24) < L
        return win if model == "hod_in" else ~win
    if model in ("fund_all", "fund_00"):
        fs = (0, 8, 16) if model == "fund_all" else (0,)
        win = np.zeros(24, dtype=bool)
        for f in fs:
            for j in range(L):
                win[(f + s + j) % 24] = True
        return win
    raise ValueError(model)


# ---------------------------------------------------------------------------------------------------------------------
# data access
# ---------------------------------------------------------------------------------------------------------------------
HOURLY_COLS = ["close", "volume", "quote_volume", "trades", "taker_buy_base"]


def _default_hourly_loader(asset: str, data: SearchData) -> Optional[pd.DataFrame]:
    from ...datasets import spot_intraday as S
    try:
        df = S.load_binance(f"{asset}USDT", "1h")
    except FileNotFoundError:
        return None
    cols = [c for c in HOURLY_COLS if c in df.columns]
    return data.truncate(df[cols].sort_index())


def _end_day(data: SearchData) -> pd.Timestamp:
    return data.close.index.max().normalize()


def _daily_calendar(data: SearchData) -> pd.DatetimeIndex:
    return pd.date_range(LOOP_START, _end_day(data), freq="1D", tz="UTC")


def _hourly_calendar(data: SearchData) -> pd.DatetimeIndex:
    return pd.date_range(LOOP_START, _end_day(data) + pd.Timedelta(hours=23), freq="1h", tz="UTC")


class _Hourly:
    """Per-asset hourly objects on the complete hourly grid + daily flow aggregates."""

    def __init__(self, raw: Optional[pd.DataFrame], cal_h: pd.DatetimeIndex, cal_d: pd.DatetimeIndex):
        self.ok = False
        self.close = np.full(len(cal_h), np.nan)
        self.flow: Optional[pd.DataFrame] = None
        if raw is None or len(raw) == 0:
            return
        raw = raw.sort_index()
        raw = raw[~raw.index.duplicated(keep="last")]
        raw = raw.loc[raw.index <= cal_h[-1]]
        if len(raw) == 0:
            return
        full = pd.date_range(raw.index[0].ceil("1h"), raw.index[-1], freq="1h")
        cl = raw["close"].astype(float).reindex(full).ffill()
        self.close = cl.reindex(cal_h).to_numpy(float)
        fl = pd.DataFrame(index=cal_d)
        for c in ("volume", "quote_volume", "trades", "taker_buy_base"):
            if c in raw.columns:
                fl[c] = raw[c].astype(float).resample("1D").sum(min_count=1).reindex(cal_d)
        self.flow = fl
        self.ok = True


def _rolling_any(x: np.ndarray, H: int) -> np.ndarray:
    """w[t] = any(x[t-H+1..t]) for a bool array."""
    cs = np.cumsum(x.astype(np.int64))
    prev = np.concatenate([np.zeros(H, dtype=np.int64), cs[:-H]]) if H < len(cs) else np.zeros(len(cs), dtype=np.int64)
    return (cs - prev) > 0


# ---------------------------------------------------------------------------------------------------------------------
# daily engine
# ---------------------------------------------------------------------------------------------------------------------
def _z(x: pd.Series, n: int) -> pd.Series:
    return (x - x.rolling(n, min_periods=n).mean()) / x.rolling(n, min_periods=n).std()


class DailyFeatures:
    def __init__(self, close: pd.Series, volume: pd.Series, flow: Optional[pd.DataFrame], cal_d: pd.DatetimeIndex):
        self.cal = cal_d
        self.close = close.astype(float).reindex(cal_d)
        self.volume = volume.astype(float).reindex(cal_d)
        self.flow = flow
        self.ret_same = self.close.pct_change(fill_method=None)
        self.valid = self.close.shift(1).notna().to_numpy()
        sma = self.close.rolling(SMA_FILTER_N, min_periods=SMA_FILTER_N).mean()
        self.fd = ((self.close > sma).shift(1).fillna(False)).to_numpy(bool)
        self._memo: Dict[Tuple, Any] = {}

    def memo(self, key, fn):
        if key not in self._memo:
            self._memo[key] = fn()
        return self._memo[key]

    def obv(self) -> pd.Series:
        def f():
            sg = np.sign(self.close.diff()).fillna(0.0)
            return (sg * self.volume.fillna(0.0)).cumsum()
        return self.memo("obv", f)

    def vol_known(self, n: int) -> np.ndarray:
        return self.memo(("vk", n), lambda: (self.volume.notna().astype(float).rolling(n + 1, min_periods=n + 1).min() == 1.0).to_numpy(bool))

    def flow_ok(self) -> bool:
        return self.flow is not None and "taker_buy_base" in self.flow.columns


def _shift_bool(s: pd.Series | np.ndarray) -> np.ndarray:
    """Signal known at the close of day t -> held over day t+1 (False at the start)."""
    a = np.asarray(s, dtype=bool)
    return np.concatenate([[False], a[:-1]])


def daily_signal(core: Dict[str, Any], F: DailyFeatures) -> np.ndarray:
    """bool (T,): held over day t (before the validity / filter masks)."""
    block, model, n = core["block"], core["model"], core["n"]
    thr, sg, h = core["thr"], core["sign"], core["h"]
    T = len(F.cal)
    if block in ("B", "C", "H"):
        return calendar_signal(core, F.cal)
    if block == "E":
        if not F.flow_ok():
            return np.zeros(T, dtype=bool)
        fl = F.flow
        if model == "tbr_z":
            tbr = F.memo("tbr", lambda: fl["taker_buy_base"] / fl["volume"].where(fl["volume"] > 0))
            z = F.memo(("tbrz", n), lambda: _z(tbr, n))
            return _shift_bool(((sg * z) > thr).to_numpy(bool))
        if model == "imb":
            def f():
                tb = fl["taker_buy_base"].rolling(n, min_periods=n).sum()
                v = fl["volume"].rolling(n, min_periods=n).sum()
                return (2.0 * tb - v) / v.where(v > 0)
            imb = F.memo(("imb", n), f)
            return _shift_bool(((sg * imb) > thr).to_numpy(bool))
        if model == "tsz":
            if "trades" not in fl.columns or "quote_volume" not in fl.columns:
                return np.zeros(T, dtype=bool)
            def f():
                ats = (fl["quote_volume"] / fl["trades"].where(fl["trades"] > 0))
                return _z(np.log(ats.where(ats > 0)), n)
            z = F.memo(("tszz", n), f)
            return _shift_bool(((sg * z) > thr).to_numpy(bool))
        raise ValueError(model)
    if block == "F":
        c = F.close
        if model == "vsurge":
            def f():
                base_v = F.volume.shift(1).rolling(n, min_periods=n).mean()
                return F.volume / base_v.where(base_v > 0)
            ratio = F.memo(("vratio", n), f)
            trig = ((ratio > thr) & ((sg * F.ret_same) > 0)).to_numpy(bool)
            cs = np.cumsum(trig.astype(np.int64))
            s1 = np.concatenate([[0], cs[:-1]])                         # cumsum of triggers up to t-1
            # any trigger in t-h..t-1  <=>  cs[t-1] - cs[t-1-h] > 0
            s2 = np.concatenate([np.zeros(h, dtype=np.int64), s1])[:T]
            return (s1 - s2) > 0
        obv = F.obv()
        vk = F.vol_known(n)
        if model == "obv_sma":
            sig = (obv > obv.rolling(n, min_periods=n).mean()).to_numpy(bool) & vk
            return _shift_bool(sig)
        ou = (obv > obv.shift(n)).to_numpy(bool)
        pu = (c > c.shift(n)).to_numpy(bool)
        if model == "obv_up":
            sig = ou
        elif model == "obv_confirm":
            sig = ou & pu
        elif model == "obv_bulldiv":
            sig = ou & ~pu
        elif model == "obv_nobear":
            sig = ~((~ou) & pu) & c.shift(n).notna().to_numpy(bool)
        else:
            raise ValueError(model)
        return _shift_bool(sig & vk)
    if block == "G" and model == "dmom":
        c = F.close
        rn = (c.shift(1) / c.shift(1 + n) - 1.0)
        return ((sg * rn) > thr).to_numpy(bool)
    raise ValueError(core)


def daily_weights(cores: Sequence[Dict[str, Any]], F: DailyFeatures) -> np.ndarray:
    """(T, M) float held weights of the DAILY cores on the loop calendar."""
    T = len(F.cal)
    W = np.zeros((T, len(cores)))
    for j, core in enumerate(cores):
        sig = daily_signal(core, F) & F.valid
        if core["filt"] == "sma200":
            sig = sig & F.fd
        W[:, j] = sig
    return W


# ---------------------------------------------------------------------------------------------------------------------
# hourly engine
# ---------------------------------------------------------------------------------------------------------------------
def hourly_weights(cores: Sequence[Dict[str, Any]], close_h: np.ndarray, fd_h: np.ndarray) -> np.ndarray:
    """(Th, M) float32 held weights over each hourly bar (bar labelled by open time); Th = 24 * days."""
    Th = len(close_h)
    Td = Th // 24
    hod = np.tile(np.arange(24), Td)
    valid = ~np.isnan(np.concatenate([[np.nan], close_h[:-1]]))
    cs = pd.Series(close_h)
    W = np.zeros((Th, len(cores)), dtype=np.float32)
    C2 = close_h.reshape(Td, 24)
    prev_last = np.concatenate([[np.nan], C2[:-1, 23]])
    for j, core in enumerate(cores):
        model = core["model"]
        if model in ("hod_in", "hod_out", "fund_all", "fund_00"):
            w = hour_pattern(core)[hod]
            if core["filt"] == "sma200":
                w = w & fd_h
        elif model == "sess":
            s, hh, thr, sg = core["s"], core["h"], core["thr"], core["sign"]
            with np.errstate(invalid="ignore", divide="ignore"):
                rf = C2[:, s - 1] / prev_last - 1.0
                trig = (sg * rf) > thr
            trig = np.where(np.isnan(rf), False, trig)
            hold = (24 - s) if hh == 0 else min(hh, 24 - s)
            m2 = np.zeros((Td, 24), dtype=bool)
            m2[:, s:s + hold] = trig[:, None]
            w = m2.ravel()
        elif model == "hmom":
            m, H, thr, sg = core["n"], core["h"], core["thr"], core["sign"]
            c1 = cs.shift(1); cm = cs.shift(1 + m)
            with np.errstate(invalid="ignore", divide="ignore"):
                rm = (c1 / cm - 1.0).to_numpy()
            trig = (sg * rm) > thr
            trig = np.where(np.isnan(rm), False, trig)
            w = _rolling_any(trig, H)
        else:
            raise ValueError(model)
        W[:, j] = (w & valid)
    return W


def aggregate_hourly(W: np.ndarray, close_h: np.ndarray, k0: int, chunk: int = 128) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Daily gross (compounded hourly path), turnover (sum over bars, entry from cash at the first kept bar) and exposure."""
    r = pd.Series(close_h).pct_change(fill_method=None).to_numpy()
    rr = np.nan_to_num(r[k0:], nan=0.0)
    lr = np.log1p(np.clip(rr, -0.999999, None))
    Wc = W[k0:]
    Tk, M = Wc.shape
    Td = Tk // 24
    G = np.zeros((Td, M)); TO = np.zeros((Td, M)); EX = np.zeros((Td, M))
    for s in range(0, M, chunk):
        w = Wc[:, s:s + chunk].astype(np.float64)
        c = w.shape[1]
        G[:, s:s + c] = np.expm1((w * lr[:, None]).reshape(Td, 24, c).sum(axis=1))
        prev = np.vstack([np.zeros((1, c)), w[:-1]])
        TO[:, s:s + c] = np.abs(w - prev).reshape(Td, 24, c).sum(axis=1)
        EX[:, s:s + c] = w.reshape(Td, 24, c).mean(axis=1)
    return G, TO, EX


# ---------------------------------------------------------------------------------------------------------------------
# family
# ---------------------------------------------------------------------------------------------------------------------
class CalendarFlowFamily(Family):
    name = FAMILY_NAME
    seed = 20231231
    description = "hour-of-day, day-of-week, turn-of-month, seasonal, funding-time, taker-flow, OBV/volume and intraday momentum-reversal rules; daily and hourly engines"

    def __init__(self, hourly_loader: Optional[Callable[[str, SearchData], Optional[pd.DataFrame]]] = None):
        self.hourly_loader = hourly_loader or _default_hourly_loader

    # -- per-asset objects --------------------------------------------------------------------------------------------------
    def _daily_features(self, data: SearchData, a: str, cal_d: pd.DatetimeIndex, hr: _Hourly) -> Optional[DailyFeatures]:
        if a not in data.ohlcv:
            return None
        d = data.ohlcv[a].copy()
        d.index = d.index.normalize()
        d = d[~d.index.duplicated(keep="last")].sort_index()
        return DailyFeatures(d["close"], d["volume"], hr.flow, cal_d)

    def _hourly(self, data: SearchData, a: str, cal_h: pd.DatetimeIndex, cal_d: pd.DatetimeIndex) -> _Hourly:
        raw = self.hourly_loader(a, data)
        if raw is not None:
            raw = data.truncate(raw)
        return _Hourly(raw, cal_h, cal_d)

    def _book(self, data: SearchData, a: str, cores: Sequence[Dict[str, Any]], cal_d, cal_h, k0d: int) -> Dict[str, np.ndarray]:
        """Daily G, TO, EX (days >= 2018-01-01, M cores) of one single-asset book."""
        Td = len(cal_d) - k0d
        M = len(cores)
        G = np.zeros((Td, M)); TO = np.zeros((Td, M)); EX = np.zeros((Td, M))
        hr = self._hourly(data, a, cal_h, cal_d)
        ih = [i for i, c in enumerate(cores) if is_hourly(c)]
        idd = [i for i, c in enumerate(cores) if not is_hourly(c)]
        F = self._daily_features(data, a, cal_d, hr)
        if hr.ok and ih:
            F_for_fd = F
            if F_for_fd is not None:
                fd_h = np.repeat(F_for_fd.fd, 24)
            else:
                fd_h = np.zeros(len(cal_h), dtype=bool)
            Wh = hourly_weights([cores[i] for i in ih], hr.close, fd_h)
            g, to, ex = aggregate_hourly(Wh, hr.close, k0d * 24)
            G[:, ih] = g; TO[:, ih] = to; EX[:, ih] = ex
            del Wh
        if F is not None and idd:
            W = daily_weights([cores[i] for i in idd], F)[k0d:]
            r = np.nan_to_num(data.returns[a].reindex(cal_d).to_numpy(float)[k0d:], nan=0.0)
            G[:, idd] = W * r[:, None]
            TO[:, idd] = base.turnover_from_weights(W)
            EX[:, idd] = W
        return dict(G=G, TO=TO, EX=EX)

    # -- generation ---------------------------------------------------------------------------------------------------------
    def generate(self, data: SearchData) -> TrialSet:
        params = all_params()
        assert len(params) == PLANNED_N
        cores = core_params()
        assert len(cores) == PLANNED_CORES
        cal_d = _daily_calendar(data)
        cal_h = _hourly_calendar(data)
        k0d = int((base.ANALYSIS_START - LOOP_START).days)
        kept_idx = cal_d[k0d:]
        Td, M, A = len(kept_idx), len(cores), len(ASSET_LABELS)
        G = np.zeros((Td, M * A)); TO = np.zeros((Td, M * A)); EX = np.zeros((Td, M * A))
        for a in ASSETS:
            bk = self._book(data, a, cores, cal_d, cal_h, k0d)
            for j, lab in enumerate(ASSET_LABELS):
                if lab == a:
                    G[:, j::A] += bk["G"]; TO[:, j::A] += bk["TO"]; EX[:, j::A] += bk["EX"]
            bsk = ASSET_LABELS.index(BASKET)
            G[:, bsk::A] += bk["G"] / len(ASSETS); TO[:, bsk::A] += bk["TO"] / len(ASSETS); EX[:, bsk::A] += bk["EX"] / len(ASSETS)
            del bk
        failed = (np.abs(EX).sum(axis=0) == 0)
        return TrialSet.from_gross(self.name, G, TO, EX, params, kept_idx, seed=self.seed, failed=failed)

    # -- weights for the TEST / tax phase (daily-engine configs only; declared in the prereg) -----------------------------------
    def weights_for(self, data: SearchData, config_id: str) -> pd.DataFrame:
        i = int(config_id.split(":")[1])
        p = all_params()[i]
        if p["model"] in HOURLY_MODELS:
            raise NotImplementedError("calendar_flow: weights_for is implemented for DAILY-engine configs only (declared in the prereg)")
        core = {k: v for k, v in p.items() if k != "asset"}
        cal_d = _daily_calendar(data)
        cal_h = _hourly_calendar(data)
        out = pd.DataFrame(0.0, index=cal_d, columns=list(data.close.columns))
        use = ASSETS if p["asset"] == BASKET else (p["asset"],)
        for a in use:
            if a not in data.ohlcv:
                continue
            hr = self._hourly(data, a, cal_h, cal_d) if core["block"] == "E" else _Hourly(None, cal_h, cal_d)
            F = self._daily_features(data, a, cal_d, hr)
            w = daily_weights([core], F)[:, 0]
            out[a] = w / len(ASSETS) if p["asset"] == BASKET else w
        return out


FAMILY = CalendarFlowFamily()
