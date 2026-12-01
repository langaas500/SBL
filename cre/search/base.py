"""Family interface, data container with hard truncation, trial-matrix container and on-disk store.

CONVENTIONS (family authors must follow; see also runner.API_SUMMARY):
  * Daily bars, UTC-midnight DatetimeIndex. Row t of `close` is the close of day t, known at the END of day t.
  * `weights[t]` = target weight HELD OVER day t, decided with rows <= t-1 only (use `lag1`). Gross return of day t is
    sum_a weights[t, a] * ret[t, a] with ret[t] = close[t] / close[t-1] - 1.
  * turnover[t] = sum_a |weights[t, a] - weights[t-1, a]| (entering from cash on the first window day); the cost of day t is
    turnover[t] * cost_per_side (Firi: 0.0090). Carry (funding, borrow) belongs in gross returns.
  * Search period: rows <= 2023-12-31 ONLY (SearchData truncates and asserts); stored matrices cover 2018-01-01..2023-12-31.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence

import numpy as np
import pandas as pd

from .. import ROOT
from ..costs import get_preset
from ..registry import Registry
from ..splits import TestToken

MASTER_ID = "MASTER_search"
MASTER_PREREG = ROOT / "experiments" / "prereg" / "MASTER_search.md"
STORE_DIR = ROOT / "experiments" / "search"
RESULTS_DIR = ROOT / "experiments" / "results"
SEARCH_END = pd.Timestamp("2023-12-31", tz="UTC")
ANALYSIS_START = pd.Timestamp("2018-01-01", tz="UTC")
TEST_START = pd.Timestamp("2024-01-01", tz="UTC")
PPY = 365.0
FAMILY_NAMES = ["trend", "momentum_vol", "mean_reversion", "vol_regime", "derivs_signals", "onchain_macro",
                "cross_section", "calendar_flow", "ml_combo", "allocation_overlays"]
DEFAULT_ASSETS = ["BTC", "ETH", "BNB", "XRP", "ADA", "LTC", "EOS", "TRX", "XLM", "ETC", "LINK", "DOGE", "SOL", "DOT",
                  "AVAX", "MATIC", "ATOM", "NEO", "DASH", "ZEC"]


class SearchDisciplineError(AssertionError):
    """Raised when a data/matrix would violate the search-period discipline (rows after 2023-12-31, etc.)."""


# ---------------------------------------------------------------------------------------------------------------------
# prereg / decision rule
# ---------------------------------------------------------------------------------------------------------------------
def load_decision_rule(path: Path | str = MASTER_PREREG) -> Dict[str, Any]:
    """The machine-readable JSON block of MASTER_search.md (single source of truth for all thresholds)."""
    text = Path(path).read_text(encoding="utf-8")
    blocks = re.findall(r"```json\s*(.*?)```", text, flags=re.S)
    if len(blocks) != 1:
        raise ValueError("MASTER prereg must contain exactly one ```json block")
    return json.loads(blocks[0])


def sha256_file(path: Path | str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def master_prereg_status(registry: Registry, path: Path | str = MASTER_PREREG, record_if_new: bool = True) -> Dict[str, Any]:
    """sha256 of the prereg now vs at first sight (registry). Records it at first sight. modified=True => AMENDMENT."""
    path = Path(path)
    sha = sha256_file(path)
    first = registry.first_prereg_sha(MASTER_ID)
    if first is None and record_if_new:
        registry.append(dict(kind="prereg", hypothesis_id=MASTER_ID, sha256=sha, path=str(path)))
        first = sha
    return dict(sha256=sha, first_seen_sha256=first, modified_since_first=(first is not None and first != sha))


def cost_per_side(preset: str = "firi") -> float:
    """Per-side proportional cost: taker fee + half spread + slippage (impact and fixed costs ignored; ASSUMPTION)."""
    c = get_preset(preset)
    return round(float(c.taker_fee + (c.half_spread_bps + c.slippage_bps + c.fx_bps + c.other_bps) / 1e4), 10)


def search_calendar(start: pd.Timestamp = ANALYSIS_START, end: pd.Timestamp = SEARCH_END) -> pd.DatetimeIndex:
    return pd.date_range(start, end, freq="1D", tz="UTC", name="date")


def stable_seed(*parts: Any) -> int:
    h = hashlib.sha256(":".join(str(p) for p in parts).encode()).digest()
    return int.from_bytes(h[:8], "little") % (2**32 - 1)


# ---------------------------------------------------------------------------------------------------------------------
# data container with hard truncation
# ---------------------------------------------------------------------------------------------------------------------
def _utc(x) -> pd.Timestamp:
    t = pd.Timestamp(x)
    return t.tz_localize("UTC") if t.tz is None else t.tz_convert("UTC")


class SearchData:
    """Daily market data, hard-truncated at `end` (2023-12-31 in the search phase; asserted).

    ohlcv : dict asset -> DataFrame(open, high, low, close, volume), UTC daily index.
    Authors that load other data (derivatives, on-chain, macro) MUST pass it through `truncate()`.
    """

    def __init__(self, ohlcv: Dict[str, pd.DataFrame], end: Optional[pd.Timestamp] = SEARCH_END, phase: str = "search",
                 token: Optional[TestToken] = None, loaders: Optional[Dict[str, Callable]] = None):
        if phase not in ("search", "test"):
            raise ValueError(phase)
        if phase == "test":
            if not isinstance(token, TestToken):
                raise SearchDisciplineError("TEST data requires a TestToken from Registry.acquire_test_lock")
            end = None
        else:
            if end is None or _utc(end) > SEARCH_END:
                raise SearchDisciplineError(f"search-phase data must end <= {SEARCH_END.date()}")
            end = _utc(end)
        self.phase, self.end, self._token = phase, end, token
        self.ohlcv = {a: self.truncate(d.sort_index()) for a, d in ohlcv.items()}
        self.extra: Dict[str, Any] = {}
        self.loaders = loaders or {}
        self.assert_clean()

    # -- truncation -------------------------------------------------------------------------------------------------
    def truncate(self, obj):
        """Return obj (DataFrame/Series with DatetimeIndex) cut to rows <= end; asserts the result."""
        if self.end is None:
            return obj
        idx = obj.index
        if not isinstance(idx, pd.DatetimeIndex):
            raise TypeError("truncate needs a DatetimeIndex")
        if idx.tz is None:
            obj = obj.copy(); obj.index = idx.tz_localize("UTC")
        out = obj.loc[: self.end + pd.Timedelta(days=1) - pd.Timedelta(nanoseconds=1)]
        assert len(out) == 0 or out.index.max() < self.end + pd.Timedelta(days=1), "truncation failed"
        return out

    def assert_clean(self) -> None:
        if self.end is None:
            return
        lim = self.end + pd.Timedelta(days=1)
        for a, d in self.ohlcv.items():
            if len(d) and d.index.max() >= lim:
                raise SearchDisciplineError(f"{a}: rows after {self.end.date()}")
        for k, v in self.extra.items():
            if isinstance(v, (pd.DataFrame, pd.Series)) and isinstance(v.index, pd.DatetimeIndex) and len(v):
                mx = v.index.max()
                mx = mx.tz_localize("UTC") if mx.tzinfo is None else mx
                if mx >= lim:
                    raise SearchDisciplineError(f"extra[{k!r}]: rows after {self.end.date()}")

    def add_extra(self, name: str, obj):
        """Register an author-loaded frame (truncated + asserted)."""
        if isinstance(obj, (pd.DataFrame, pd.Series)):
            obj = self.truncate(obj)
        self.extra[name] = obj
        self.assert_clean()
        return obj

    # -- views ------------------------------------------------------------------------------------------------------
    @property
    def assets(self) -> List[str]:
        return list(self.ohlcv)

    def field(self, name: str = "close", assets: Optional[Sequence[str]] = None) -> pd.DataFrame:
        a = list(assets) if assets is not None else self.assets
        return pd.DataFrame({x: self.ohlcv[x][name] for x in a}).sort_index()

    @property
    def close(self) -> pd.DataFrame:
        return self.field("close")

    @property
    def returns(self) -> pd.DataFrame:
        """Simple close-to-close daily returns (row t = close[t]/close[t-1]-1; same-day, NOT lagged)."""
        return self.close.pct_change(fill_method=None)

    def with_end(self, end) -> "SearchData":
        """Copy truncated at an earlier `end` (causality checks)."""
        end = _utc(end)
        if self.end is not None and end > self.end:
            raise SearchDisciplineError("with_end can only shorten")
        d = SearchData({a: v.loc[: end + pd.Timedelta(days=1) - pd.Timedelta(nanoseconds=1)] for a, v in self.ohlcv.items()},
                       end=end, loaders=self.loaders)
        for k, v in self.extra.items():
            d.extra[k] = d.truncate(v) if isinstance(v, (pd.DataFrame, pd.Series)) else v
        return d

    # -- lazy loaders over data/ (all truncated) --------------------------------------------------------------------
    def panel(self, source: str = "coinmetrics", assets: Optional[Sequence[str]] = None) -> pd.DataFrame:
        """Wide close panel from data/spot_daily_wide (includes dead assets for coinmetrics). Truncated."""
        from ..datasets import spot_daily_wide as W
        if "panel" in self.loaders:
            df = self.loaders["panel"](source, assets)
        else:
            df = W.load_close(assets, source=source)
        return self.truncate(df)

    def universe_at(self, date, n: int = 100, lag_days: int = 1) -> List[str]:
        """Point-in-time top-n universe usable on `date` (lag >= 1 day). `date` must be within the search period."""
        if lag_days < 1:
            raise SearchDisciplineError("universe lag_days must be >= 1")
        if self.end is not None and _utc(date) > self.end:
            raise SearchDisciplineError("universe date after search end")
        from ..datasets import spot_daily_wide as W
        return W.universe_at(date, n=n, lag_days=lag_days)


def load_search_data(assets: Sequence[str] = tuple(DEFAULT_ASSETS), token: Optional[TestToken] = None,
                     end: pd.Timestamp = SEARCH_END, min_rows: int = 400) -> SearchData:
    """Core daily OHLCV from data/spot_daily_wide: Binance {A}USDT 1d; close before the Binance listing is filled from the
    CoinMetrics PriceUSD reference rate (marked in `ohlcv[a]['src']`; open/high/low/volume stay NaN there).
    Survivorship (ASSUMPTION): the default asset list is chosen ex post (assets that still exist / were large)."""
    from ..datasets import spot_daily_wide as W
    out: Dict[str, pd.DataFrame] = {}
    for a in assets:
        try:
            b = W.load_ohlcv("binance", f"{a}USDT")
        except FileNotFoundError:
            b = None
        try:
            cm = W.load_coinmetrics(a.lower())
            cmc = cm["PriceUSD"].fillna(cm["ReferenceRateUSD"]) if "ReferenceRateUSD" in cm else cm["PriceUSD"]
        except (FileNotFoundError, KeyError):
            cmc = None
        if b is None and cmc is None:
            continue
        if b is None:
            df = pd.DataFrame({"close": cmc}); df["src"] = "coinmetrics"
        else:
            df = b.copy(); df["src"] = "binance"
            if cmc is not None:
                pre = cmc[cmc.index < df.index[0]].dropna()
                if len(pre):
                    pdf = pd.DataFrame({"close": pre}); pdf["src"] = "coinmetrics"
                    df = pd.concat([pdf, df]).sort_index()
        for c in ("open", "high", "low", "volume"):
            if c not in df:
                df[c] = np.nan
        df = df[~df.index.duplicated(keep="last")]
        if len(df) >= min_rows:
            out[a] = df[["open", "high", "low", "close", "volume", "src"]]
    if token is not None:
        return SearchData(out, phase="test", token=token)
    return SearchData(out, end=end)


# ---------------------------------------------------------------------------------------------------------------------
# helpers for family authors
# ---------------------------------------------------------------------------------------------------------------------
def grid(**axes: Sequence[Any]) -> List[Dict[str, Any]]:
    """Cartesian product of parameter axes, in deterministic (insertion) order."""
    keys = list(axes)
    return [dict(zip(keys, vals)) for vals in itertools.product(*[list(axes[k]) for k in keys])]


def lag1(x):
    """Shift a signal by one day so that weights[t] only uses information up to t-1."""
    return x.shift(1) if hasattr(x, "shift") else np.concatenate([np.full((1,) + x.shape[1:], np.nan), x[:-1]], axis=0)


def param_hash(params: Dict[str, Any]) -> str:
    return hashlib.sha1(json.dumps(params, sort_keys=True, default=str, separators=(",", ":")).encode()).hexdigest()[:12]


def turnover_from_weights(W: np.ndarray) -> np.ndarray:
    """W: (T,N) or (T,N,A) held weights. Returns (T,N) turnover (sum over assets of |dw|), first row enters from cash."""
    W = np.nan_to_num(np.asarray(W, dtype=float), nan=0.0)
    prev = np.concatenate([np.zeros_like(W[:1]), W[:-1]], axis=0)
    d = np.abs(W - prev)
    return d.sum(axis=2) if W.ndim == 3 else d


def _scalar(v):
    if isinstance(v, (bool, int, float, str, np.integer, np.floating, np.bool_)) or v is None:
        return v.item() if isinstance(v, (np.integer, np.floating, np.bool_)) else v
    return json.dumps(v, default=str, sort_keys=True)


@dataclass
class TrialSet:
    """T x N matrix of daily NET returns plus meta, turnover and exposure so that costs can be recomputed.

    gross = returns + turnover * cost_per_side  (exactly; `gross()` recovers it)."""
    family: str
    returns: pd.DataFrame
    meta: pd.DataFrame
    turnover: pd.DataFrame
    exposure: pd.DataFrame
    cost_per_side: float
    seed: int = 0

    # -- construction -----------------------------------------------------------------------------------------------
    @classmethod
    def from_gross(cls, family: str, gross, turnover, exposure, params: Sequence[Dict[str, Any]], index: pd.DatetimeIndex,
                   cost_per_side_: Optional[float] = None, seed: int = 0, failed: Optional[Sequence[bool]] = None) -> "TrialSet":
        """gross/turnover/exposure: arrays (T_i, N) on `index` (any span; cropped/zero-padded to the analysis calendar).
        NOTE: turnover must already be computed on the window with entry from cash (use cls.from_weights to do it for you)."""
        c = cost_per_side() if cost_per_side_ is None else float(cost_per_side_)
        cal = search_calendar()
        n = len(params)
        if n == 0:
            raise ValueError("a family must produce at least one configuration")
        idx = pd.DatetimeIndex(index)
        idx = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
        if len(idx) and idx.max() > SEARCH_END + pd.Timedelta(days=1) - pd.Timedelta(nanoseconds=1):
            raise SearchDisciplineError(f"{family}: returns extend beyond {SEARCH_END.date()}")

        def _align(a, fill=0.0):
            a = np.asarray(a, dtype=float)
            if a.shape != (len(idx), n):
                raise ValueError(f"{family}: array shape {a.shape} != ({len(idx)}, {n})")
            return pd.DataFrame(a, index=idx.normalize()).reindex(cal)

        g, to, ex = _align(gross), _align(turnover), _align(exposure)
        nan_mask = g.isna().to_numpy() | to.isna().to_numpy()
        n_nan = nan_mask.sum(axis=0)
        gv = np.where(nan_mask, 0.0, g.to_numpy()); tv = np.where(nan_mask, 0.0, to.to_numpy())
        ev = np.nan_to_num(ex.to_numpy(), nan=0.0)
        gv = np.nan_to_num(gv, nan=0.0, posinf=0.0, neginf=0.0)
        ids = [f"{family}:{i:05d}" for i in range(n)]
        net = gv - tv * c
        meta = pd.DataFrame([{f"p_{k}": _scalar(v) for k, v in p.items()} for p in params], index=pd.Index(ids, name="config_id"))
        meta.insert(0, "family", family)
        meta.insert(1, "param_hash", [param_hash(p) for p in params])
        meta["n_nan_filled"] = n_nan.astype(int)
        meta["n_active_days"] = (np.abs(ev) > 1e-12).sum(axis=0).astype(int)
        meta["mean_turnover"] = tv.mean(axis=0)
        meta["failed"] = np.asarray(failed, dtype=bool) if failed is not None else (n_nan == len(cal))
        mk = lambda a: pd.DataFrame(a, index=cal, columns=ids)
        ts = cls(family, mk(net), meta, mk(tv.astype(np.float32)), mk(ev.astype(np.float32)), c, seed)
        ts.validate()
        return ts

    @classmethod
    def from_weights(cls, family: str, asset_ret: pd.DataFrame | pd.Series, W: np.ndarray, params: Sequence[Dict[str, Any]],
                     carry: Optional[np.ndarray] = None, cost_per_side_: Optional[float] = None, seed: int = 0,
                     chunk: int = 512, failed: Optional[Sequence[bool]] = None) -> "TrialSet":
        """Vectorised builder. asset_ret: (T,) Series or (T,A) DataFrame of same-day simple returns (index = dates).
        W: held weights (T,N) for one asset, or (T,N,A). carry: optional per-day carry per unit weight, same shape as W
        (e.g. -funding for longs). Rows outside the analysis window are cropped BEFORE turnover (entry from cash)."""
        R = asset_ret.to_frame("x") if isinstance(asset_ret, pd.Series) else asset_ret
        idx = R.index
        idx = idx.tz_localize("UTC") if idx.tz is None else idx
        W = np.asarray(W, dtype=float)
        if W.ndim == 2:
            W = W[:, :, None]
        if W.shape[0] != len(idx) or W.shape[2] != R.shape[1]:
            raise ValueError(f"W shape {W.shape} incompatible with returns {R.shape}")
        keep = (idx >= ANALYSIS_START) & (idx <= SEARCH_END + pd.Timedelta(days=1) - pd.Timedelta(nanoseconds=1))
        W = np.nan_to_num(W[keep], nan=0.0)
        r = np.nan_to_num(R.to_numpy(dtype=float)[keep], nan=0.0)
        Tn, N, A = W.shape
        gross = np.empty((Tn, N)); tov = np.empty((Tn, N)); expo = np.abs(W).sum(axis=2)
        cw = None if carry is None else np.nan_to_num(np.asarray(carry, dtype=float).reshape(W.shape if np.ndim(carry) == 3 else W.shape[:2] + (1,))[keep])
        for s in range(0, N, chunk):
            w = W[:, s:s + chunk, :]
            g = np.einsum("tna,ta->tn", w, r)
            if cw is not None:
                g = g + (w * cw[:, s:s + chunk, :]).sum(axis=2)
            gross[:, s:s + chunk] = g
            tov[:, s:s + chunk] = turnover_from_weights(w)
        return cls.from_gross(family, gross, tov, expo, params, idx[keep], cost_per_side_, seed, failed)

    # -- accessors --------------------------------------------------------------------------------------------------
    @property
    def n(self) -> int:
        return self.returns.shape[1]

    def gross(self) -> pd.DataFrame:
        return self.returns + self.turnover.astype(float) * self.cost_per_side

    def recost(self, mult: float = 1.0, cost: Optional[float] = None) -> pd.DataFrame:
        """Net returns under a different per-side cost (default: current x mult)."""
        c = (self.cost_per_side if cost is None else cost) * mult
        return self.gross() - self.turnover.astype(float) * c

    def sha256(self) -> str:
        h = hashlib.sha256()
        h.update(np.ascontiguousarray(self.returns.to_numpy()).tobytes())
        h.update("|".join(self.returns.columns).encode())
        return h.hexdigest()

    def validate(self) -> None:
        cal = search_calendar()
        if self.returns.index.max() > SEARCH_END + pd.Timedelta(days=1) - pd.Timedelta(nanoseconds=1):
            raise SearchDisciplineError("matrix extends beyond the search end")
        if not self.returns.index.equals(cal):
            raise ValueError("returns index must equal the search calendar")
        if not (self.returns.columns.is_unique and list(self.returns.columns) == list(self.meta.index)):
            raise ValueError("config ids must be unique and match meta")
        if not np.isfinite(self.returns.to_numpy()).all():
            raise ValueError("non-finite returns")
        if self.returns.shape != self.turnover.shape or self.returns.shape != self.exposure.shape:
            raise ValueError("shape mismatch among returns/turnover/exposure")
        if (self.returns.to_numpy() < -1.0).any():
            raise ValueError("a daily net return below -100%")


# ---------------------------------------------------------------------------------------------------------------------
# Family interface
# ---------------------------------------------------------------------------------------------------------------------
class Family(ABC):
    """Subclass, set `name` (one of FAMILY_NAMES), implement `generate`, expose a module-level `FAMILY = MyFamily()` in
    cre/search/families/<name>.py (or `get_family()`)."""
    name: str = "unnamed"
    description: str = ""
    seed: int = 20231231

    def rng(self, salt: str = "") -> np.random.Generator:
        return np.random.default_rng(stable_seed(self.seed, self.name, salt))

    @abstractmethod
    def generate(self, data: SearchData) -> TrialSet:
        """Return the TrialSet of ALL configurations (never drop/skip one). Must be deterministic and causal."""

    def weights_for(self, data: SearchData, config_id: str) -> pd.DataFrame:
        """Held weights (index = data calendar, columns = assets present in data.close) of ONE config; used only in the TEST
        phase for the tax ledger. Must reproduce the config's searched returns (checked)."""
        raise NotImplementedError(f"{self.name}: weights_for not implemented (finalists of this family cannot be tax-tested)")


# ---------------------------------------------------------------------------------------------------------------------
# causality check
# ---------------------------------------------------------------------------------------------------------------------
def assert_causal(family: Family, data: SearchData, cuts: Sequence[str] = ("2021-06-30",), atol: float = 1e-9,
                  full: Optional[TrialSet] = None) -> None:
    """Regenerate on data truncated at each cut; returns up to the cut must equal the full-data ones (no look-ahead)."""
    full = full or family.generate(data)
    for cut in cuts:
        part = family.generate(data.with_end(cut))
        if list(part.returns.columns) != list(full.returns.columns):
            raise SearchDisciplineError(f"{family.name}: config set depends on data length (cut {cut})")
        c = _utc(cut) + pd.Timedelta(days=1) - pd.Timedelta(nanoseconds=1)
        a = full.returns.loc[:c].to_numpy(); b = part.returns.loc[:c].to_numpy()
        # the truncated run must have zero (flat) rows after the cut or be cropped; compare only up to the cut
        if not np.allclose(a, b, atol=atol, rtol=0):
            bad = np.where(~np.isclose(a, b, atol=atol, rtol=0).all(axis=0))[0]
            raise SearchDisciplineError(f"{family.name}: look-ahead detected at cut {cut} in {len(bad)} configs, e.g. {list(full.returns.columns[bad[:3]])}")


# ---------------------------------------------------------------------------------------------------------------------
# on-disk store + registry logging
# ---------------------------------------------------------------------------------------------------------------------
def _paths(store_dir: Path, family: str) -> Dict[str, Path]:
    s = Path(store_dir)
    return dict(returns=s / f"{family}.parquet", meta=s / f"{family}.meta.parquet", turnover=s / f"{family}.turnover.parquet",
                exposure=s / f"{family}.exposure.parquet", info=s / f"{family}.info.json", ever=s / f"{family}.trials_ever.txt")


def read_ever(store_dir: Path, family: str) -> set:
    p = _paths(store_dir, family)["ever"]
    return set(p.read_text().split()) if p.exists() else set()


def save_trialset(ts: TrialSet, store_dir: Path | str = STORE_DIR, registry: Optional[Registry] = None) -> Dict[str, Any]:
    """Write the matrix (parquet, zstd), meta, turnover/exposure and info.json; append the configs to the append-only
    'ever evaluated' file and log N to the registry. Returns the info dict."""
    store_dir = Path(store_dir); store_dir.mkdir(parents=True, exist_ok=True)
    p = _paths(store_dir, ts.family)
    ts.validate()
    ts.returns.to_parquet(p["returns"], compression="zstd")
    ts.meta.to_parquet(p["meta"], compression="zstd")
    ts.turnover.to_parquet(p["turnover"], compression="zstd")
    ts.exposure.to_parquet(p["exposure"], compression="zstd")
    ever_before = read_ever(store_dir, ts.family)
    keys = set(ts.meta["param_hash"])
    new = sorted(keys - ever_before)
    with open(p["ever"], "a", encoding="utf-8") as f:
        for h in new:
            f.write(h + "\n")
    ever_after = ever_before | keys
    info = dict(family=ts.family, n=int(ts.n), T=int(len(ts.returns)), sha256=ts.sha256(), seed=int(ts.seed),
                cost_per_side=ts.cost_per_side, start=str(ts.returns.index[0].date()), end=str(ts.returns.index[-1].date()),
                n_ever=len(ever_after), n_new_vs_previous=len(new), n_dropped_vs_previous=len(ever_before - keys),
                n_failed=int(ts.meta["failed"].sum()), n_duplicate_param_hash=int(ts.n - len(keys)))
    p["info"].write_text(json.dumps(info, indent=2, sort_keys=True))
    if registry is not None:
        registry.append(dict(kind="search_family", hypothesis_id=f"{MASTER_ID}/{ts.family}", family=ts.family, **{k: v for k, v in info.items() if k != "family"}))
    return info


def load_trialset(family: str, store_dir: Path | str = STORE_DIR) -> TrialSet:
    p = _paths(Path(store_dir), family)
    info = json.loads(p["info"].read_text())
    ts = TrialSet(family, pd.read_parquet(p["returns"]), pd.read_parquet(p["meta"]), pd.read_parquet(p["turnover"]),
                  pd.read_parquet(p["exposure"]), float(info["cost_per_side"]), int(info["seed"]))
    ts.validate()
    if ts.sha256() != info["sha256"]:
        raise SearchDisciplineError(f"{family}: stored matrix does not match its recorded sha256")
    return ts


def search_n_trials(registry: Registry, family: Optional[str] = None) -> int:
    """N of the LATEST logged run of each family (summed if family is None) from the registry."""
    last: Dict[str, int] = {}
    for r in registry.read():
        if r.get("kind") == "search_family":
            last[r["family"]] = int(r["n"])
    return sum(last.values()) if family is None else last.get(family, 0)
