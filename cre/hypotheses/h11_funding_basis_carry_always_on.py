"""h11_funding_basis_carry_always_on: delta-neutral cash-and-carry (long spot, short USDT-margined perp, always on).

RESEARCH ONLY (not tradable for Norwegian retail). Own backtester because the long/flat spot engine in `cre` cannot model a
short leg. TEST split is never loaded by this module's public entry points unless a caller passes end >= 2024-01-01; the runner
script (experiments/scripts/h11_run.py) hard-caps `end` at 2023-12-31.

Claim tags: PROOF (math), EMPIRICAL (observed), ASSUMPTION.

Causality: the strategy has NO forecasting signal (target weight is constant 1). The only decisions are margin rebalances: a flag is
computed from state at the CLOSE of day t and executed at the OPEN of day t+1 (spot open, perp open). Funding is realised P&L at its
settlement time (not a signal). `simulate(data[:k])` equals `simulate(data)` on the first k days (tested).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import pandas as pd

from . import Hypothesis
from ..costs import get_preset
from ..tax import TaxConfig, TaxLedger
from .. import stats as S
from .. import ROOT

HYPOTHESIS = Hypothesis(
    id="h11_funding_basis_carry_always_on", family="carry",
    description="Always-on delta-neutral carry: long spot BTC/ETH + short USDT-margined perp (research only).",
    expected_sign=+1, param_grid={"mf": [1.0, 0.5]}, assets=["BTC", "ETH"], interval="1d")

DERIV = ROOT / "data" / "derivatives"
PERP_TAKER_FEE = 0.0005      # ASSUMPTION: Binance/Kraken-Futures-like taker fee
PERP_SLIP = 2e-4             # ASSUMPTION: 2 bps slippage per traded perp notional
MAINT_MARGIN = 0.01          # ASSUMPTION: 1% maintenance margin (BTC/ETH tiers are lower, so conservative)
BAND_LO, BAND_HI = 0.6, 1.4  # pre-registered rebalance band on margin ratio relative to mf
SPLIT_END = {"train": "2021-12-31", "validation": "2023-12-31"}
SPLIT_START = {"train": "2020-01-01", "validation": "2022-01-01"}


def signal(df: pd.DataFrame, params: dict) -> pd.Series:
    """Interface stub for the long/flat engine: constant full exposure (the short perp leg lives in `simulate`)."""
    return pd.Series(1.0, index=df.index)


# ------------------------------------------------------------------------------------------------ data
@dataclass
class CarryData:
    spot: pd.DataFrame      # daily OHLC (UTC date index), spot
    perp: pd.DataFrame      # daily OHLC (UTC date index), perp
    funding: pd.Series      # sum of funding rates per UTC day (events rounded to the second, dated by settlement time)
    mark_high: Optional[pd.Series] = None   # daily max of 1h MARK-price highs (liquidation trigger price); falls back to perp last-trade high


def _day_index(ix: pd.DatetimeIndex) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(ix).tz_convert("UTC").normalize()


def load_carry_data(asset: str, end: str = "2023-12-31") -> CarryData:
    """Offline loader; rows after `end` are dropped (default keeps TEST invisible). Quality: drop duplicate stamps, require both
    legs present on the same date (inner join), no forward-fill."""
    from ..data import load_ohlcv
    spot = load_ohlcv(asset, "1d")
    spot = spot[~spot.index.duplicated()]
    perp = pd.read_parquet(DERIV / "binance_um_klines_1d" / f"{asset}USDT.parquet")
    perp.index = _day_index(perp.index)
    perp = perp[~perp.index.duplicated()].sort_index()
    f = pd.read_parquet(DERIV / "binance_um_funding" / f"{asset}USDT.parquet")["funding_rate"]
    f.index = pd.DatetimeIndex(f.index).floor("s")
    f = f[~f.index.duplicated()].sort_index()
    fday = f.groupby(_day_index(f.index)).sum()
    idx = spot.index.intersection(perp.index)
    cut = pd.Timestamp(end, tz="UTC")
    idx = idx[idx <= cut]
    mk = pd.read_parquet(DERIV / "binance_um_markPriceKlines_1h" / f"{asset}USDT.parquet")["high"]
    mk = mk[~mk.index.duplicated()]
    mh = mk.groupby(_day_index(mk.index)).max().reindex(idx)
    return CarryData(spot.loc[idx, ["open", "high", "low", "close"]], perp.loc[idx, ["open", "high", "low", "close"]],
                     fday.reindex(idx).fillna(0.0), mh)


def cash_rate_daily(index: pd.DatetimeIndex) -> pd.Series:
    """NOK interbank rate proxy (FRED IRSTCI01NOM156N, % p.a., monthly) -> daily simple rate; month value applies from the month
    start (ASSUMPTION: generous, the series is published with a lag; benchmark only)."""
    s = pd.read_parquet(ROOT / "data" / "sentiment_macro" / "fred" / "IRSTCI01NOM156N.parquet")["value"] / 100.0
    s.index = pd.DatetimeIndex(s.index).tz_convert("UTC")
    return (s.reindex(index, method="ffill") / 365.25).fillna(0.0)


# ------------------------------------------------------------------------------------------------ simulation
@dataclass
class CarryResult:
    equity_gross: pd.Series    # USD(T) equity before any tax (marked daily)
    equity_net: pd.Series      # after tax (paid + latent), last point also after exit costs
    year_table: pd.DataFrame
    n_rebalances: int
    liquidations: int
    fees_usd: float
    tax_paid_usd: float
    funding_usd: float
    min_margin_ratio: float


def simulate(d: CarryData, start: str, end: str, mf: float, preset: str = "firi", capital: float = 100_000.0,
             tax: Optional[TaxConfig] = None) -> CarryResult:
    cm = get_preset(preset)
    tax = tax or TaxConfig(rate=0.22, method="FIFO", loss_mode="carry_forward")
    cs = (cm.half_spread_bps + cm.slippage_bps) / 1e4           # spot price concession per side
    cfee = cm.taker_fee + cm.other_rate()                       # spot fee + FX/other, fraction of notional
    cp = PERP_SLIP; pfee = PERP_TAKER_FEE
    lo, hi = pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC")
    ix = d.spot.index[(d.spot.index >= lo) & (d.spot.index <= hi)]
    So, Sh, Sc = (d.spot.loc[ix, c].values for c in ("open", "high", "close"))
    Po, Ph, Pc = (d.perp.loc[ix, c].values for c in ("open", "high", "close"))
    fund = d.funding.loc[ix].values
    if d.mark_high is not None:                     # liquidation is triggered by MARK price; daily last-trade highs contain glitch prints
        Ph = np.fmax(d.mark_high.reindex(ix).values, Po)
    ledger = TaxLedger(tax)
    spot_real: Dict[int, float] = {}
    deriv_ytd = 0.0
    q = 0.0; m = float(capital); flag = True
    eg, en = [], []
    fees = 0.0; tax_paid = 0.0; fund_tot = 0.0; nreb = 0; liq = 0; minratio = np.inf
    rows = []                                               # per-year net accounting
    cur_year = ix[0].year
    dead = False
    prev_close_P = None
    for t in range(len(ix)):
        day = ix[t]
        if day.year != cur_year:                            # settle tax of the finished year on the first day of the new year
            ledger.realized[cur_year] = spot_real.get(cur_year, 0.0) + deriv_ytd
            tx = ledger.settle_year(cur_year)
            m -= tx; tax_paid += tx
            cur_year = day.year; deriv_ytd = 0.0
        if q > 0 and prev_close_P is not None:               # overnight variation margin on the short leg (close t-1 -> open t)
            ov = -q * (Po[t] - prev_close_P)
            m += ov; deriv_ytd += ov
        if flag:
            E = q * So[t] + m
            qn = q
            for _ in range(3):                               # fixed point: target size net of own trading costs
                dq = qn - q
                cost = abs(dq) * (So[t] * (cs + cfee) + Po[t] * (cp + pfee))
                qn = (E - cost) / (So[t] + mf * Po[t])
            dq = qn - q
            if abs(dq) > 1e-12:
                sp_cost = abs(dq) * So[t] * (cs + cfee); pp_cost = abs(dq) * Po[t] * (cp + pfee)
                if dq > 0:
                    total = dq * So[t] + sp_cost
                    ledger.buy(dq, total)
                    m -= total
                else:
                    proceeds = -dq * So[t] - sp_cost
                    g = ledger.sell(day.year, -dq, proceeds)
                    spot_real[day.year] = spot_real.get(day.year, 0.0) + g
                    ledger.realized[day.year] = spot_real[day.year] + deriv_ytd
                    m += proceeds
                m -= pp_cost; deriv_ytd -= pp_cost
                fees += sp_cost + pp_cost
                q = qn; nreb += 1
            flag = False
        if q > 0:
            m_open = m                                       # margin right after the open (adverse excursion is measured from here)
            iv = -q * (Pc[t] - Po[t]); m += iv; deriv_ytd += iv
            fcr = q * Po[t] * fund[t]; m += fcr; deriv_ytd += fcr; fund_tot += fcr
            m_h = m_open - q * (Ph[t] - Po[t])
            if m_h / (q * Ph[t]) < MAINT_MARGIN:
                liq += 1                                     # config is INVALID; stop evolving (equity frozen, flagged)
                dead = True
            ratio = m / (q * Pc[t]); minratio = min(minratio, ratio)
            flag = bool(ratio < BAND_LO * mf or ratio > BAND_HI * mf)
        prev_close_P = Pc[t]
        if dead:
            E_c = max(q * Sc[t] + m, 0.0)
            eg.extend([E_c] * (len(ix) - t)); en.extend([E_c] * (len(ix) - t))
            q = 0.0; m = E_c
            break
        E_c = q * Sc[t] + m
        ledger.realized[cur_year] = spot_real.get(cur_year, 0.0) + deriv_ytd
        liq_proceeds = q * Sc[t] * (1 - cs - cfee)
        latent = ledger.latent_tax(cur_year, liq_proceeds - 0.0) if q > 0 else ledger.latent_tax(cur_year, 0.0)
        eg.append(E_c); en.append(E_c - latent)
    # exit (last point): unwind both legs, withdraw fee, tax on everything
    if dead:
        eq_g = pd.Series(eg[:len(ix)], ix); eq_n = eq_g.copy()
        yr = [dict(year=int(y), net_return=float('nan')) for y in sorted(set(ix.year))]
        return CarryResult(eq_g, eq_n, pd.DataFrame(yr).set_index("year"), nreb, liq, fees, tax_paid, fund_tot, float(minratio))
    exit_spot = q * Sc[-1] * (cs + cfee); exit_perp = q * Pc[-1] * (cp + pfee)
    withdraw = cm.withdraw_fixed_nok / 10.5
    ledger.realized[cur_year] = spot_real.get(cur_year, 0.0) + deriv_ytd - exit_perp
    latent = ledger.latent_tax(cur_year, q * Sc[-1] - exit_spot)
    en[-1] = eg[-1] - exit_spot - exit_perp - withdraw - latent
    eq_g = pd.Series(eg, ix); eq_n = pd.Series(en, ix)
    # per-year table (net of tax, incl. latent): value at year start = previous year-end net value (capital for the first year)
    yr = []
    prev = float(capital)
    for y, grp in eq_n.groupby(eq_n.index.year):
        end_v = float(grp.iloc[-1])
        g0 = float(eq_g[eq_g.index.year == y].iloc[-1])
        yr.append(dict(year=int(y), net_return=end_v / prev - 1))
        prev = end_v
    return CarryResult(eq_g, eq_n, pd.DataFrame(yr).set_index("year"), nreb, liq, fees, tax_paid, fund_tot,
                       float(minratio if np.isfinite(minratio) else np.nan))


# ------------------------------------------------------------------------------------------------ benchmarks
def buy_hold(d: CarryData, start: str, end: str, preset: str = "firi", capital: float = 100_000.0,
             tax: Optional[TaxConfig] = None) -> pd.Series:
    """Spot buy-and-hold in USD(T) after costs and latent tax (entry at first open, liquidation at last close)."""
    cm = get_preset(preset); tax = tax or TaxConfig()
    cs = (cm.half_spread_bps + cm.slippage_bps) / 1e4; cfee = cm.taker_fee + cm.other_rate()
    lo, hi = pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC")
    ix = d.spot.index[(d.spot.index >= lo) & (d.spot.index <= hi)]
    So = d.spot.loc[ix, "open"].values; Sc = d.spot.loc[ix, "close"].values
    q = capital / (So[0] * (1 + cs + cfee)); led = TaxLedger(tax); led.buy(q, capital)
    out = []
    for t in range(len(ix)):
        proceeds = q * Sc[t] * (1 - cs - cfee) - (cm.withdraw_fixed_nok / 10.5 if t == len(ix) - 1 else 0.0)
        out.append(proceeds - led.latent_tax(ix[t].year, proceeds))
    return pd.Series(out, ix)


def cash_net(index: pd.DatetimeIndex, capital: float = 100_000.0, tax_rate: float = 0.22) -> pd.Series:
    r = cash_rate_daily(index) * (1 - tax_rate)
    return capital * (1 + r.shift(1).fillna(0.0)).cumprod()


def vol_matched(r_strat: np.ndarray, r_bh: np.ndarray, r_cash: np.ndarray) -> Dict[str, object]:
    w = S.vol_matched_weight(r_strat, r_bh)
    return dict(w=w, ret=w * r_bh + (1 - w) * r_cash)


def cagr(eq: pd.Series, capital: float = 100_000.0) -> float:
    yrs = (eq.index[-1] - eq.index[0] + pd.Timedelta(days=1)) / pd.Timedelta(days=365.25)
    return float((eq.iloc[-1] / capital) ** (1 / yrs) - 1)
