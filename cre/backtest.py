"""Bar-based spot backtest engine (single asset, long/flat target weight in [0,1]), NOK-denominated, tax-aware.

Timing (no look-ahead): position[t] is the target weight decided with data through the CLOSE of bar t. It is executed at the
OPEN of bar t + 1 + cost.delay_bars. Equity is marked at bar close. Prices are USD; cash and equity are in NOK (USD/NOK uses
the previous ECB fixing, see data.fx_series).

Execution model:
  * market orders: pay taker fee + half spread + slippage + sqrt impact (spread/slippage widened on shock bars)
  * limit orders: placed at open*(1 -/+ limit_offset_bps); fill requires the bar to trade through the limit AND a Bernoulli
    draw with p=cost.limit_fill_prob; a fill executes `partial_fill_frac` of the missing quantity; the remainder is retried
    on the next bar because orders are re-derived from the target each bar. Maker fee. (Adverse selection is only modelled
    via the fill probability - ASSUMPTION.)
  * missing liquidity: quantity per bar capped at max_participation * bar volume (base units)
  * rebalance band: trade only if |target - current weight| > band, or if target == 0 (full exit)
  * integer sizing: units floored to lot_step; orders below min_notional_nok are skipped (full exits exempt)
  * cash earns cash_apr (default 0 = flag; no tax on interest modelled)
All randomness comes from a seeded generator (cfg.seed) -> deterministic.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from .costs import CostModel, ZERO
from .tax import TaxConfig, TaxLedger, EPS


@dataclass
class BacktestConfig:
    capital_nok: float = 100_000.0
    cost: CostModel = ZERO
    tax: Optional[TaxConfig] = field(default_factory=TaxConfig)
    order_type: str = "market"            # 'market' | 'limit'
    band: float = 0.05
    lot_step: float = 1e-5
    min_notional_nok: float = 100.0
    max_participation: float = 0.10
    cash_apr: float = 0.0
    limit_offset_bps: float = 0.0
    liquidate_at_end: bool = True
    seed: int = 0


@dataclass
class BacktestResult:
    equity_nok: pd.Series
    equity_usd: pd.Series
    units: pd.Series
    weight: pd.Series
    trades: pd.DataFrame
    round_trips: pd.DataFrame
    tax_table: pd.DataFrame
    final_gross_nok: float          # cash + liquidation proceeds before tax (after liquidation costs)
    latent_tax_nok: float           # tax due on the last year if everything were sold at the end
    final_net_nok: float            # after latent tax and withdrawal fee
    initial_nok: float
    fees_nok: float
    traded_notional_nok: float
    fx_assumed: bool
    config: BacktestConfig

    @property
    def equity_net(self) -> pd.Series:
        """Equity curve with the last point replaced by the after-tax liquidation value."""
        e = self.equity_nok.copy()
        e.iloc[-1] = self.final_net_nok
        return e


def _fx_to_array(fx, index) -> (np.ndarray, bool):
    if fx is None:
        from .data import fx_series
        s = fx_series(index)
    elif np.isscalar(fx):
        s = pd.Series(float(fx), index=index); s.attrs["fx_assumed"] = True
    else:
        s = fx.reindex(index).ffill().bfill()
        s.attrs["fx_assumed"] = fx.attrs.get("fx_assumed", False)
    return s.values.astype(float), bool(s.attrs.get("fx_assumed", False))


def run_backtest(df: pd.DataFrame, position: pd.Series, cfg: BacktestConfig, fx=None,
                 start=None, end=None) -> BacktestResult:
    """Run the engine over df[start:end]. `position` must be indexed like df (signal known at each bar's close)."""
    cost = cfg.cost
    pos = position.reindex(df.index).astype(float)
    delay = 1 + int(cost.delay_bars)
    lagged = pos.shift(delay).fillna(0.0).clip(0.0, 1.0)      # lag on the FULL series so warm-up signals carry into the slice
    fxa_full, fx_assumed = _fx_to_array(fx, df.index)
    mask = np.ones(len(df), bool)
    if start is not None:
        mask &= df.index >= pd.Timestamp(start, tz="UTC") if pd.Timestamp(start).tzinfo is None else df.index >= pd.Timestamp(start)
    if end is not None:
        mask &= df.index <= pd.Timestamp(end, tz="UTC") if pd.Timestamp(end).tzinfo is None else df.index <= pd.Timestamp(end)
    idx = df.index[mask]
    if len(idx) < 2:
        raise ValueError("backtest window has fewer than 2 bars")
    o = df["open"].values[mask]; h = df["high"].values[mask]; l = df["low"].values[mask]
    c = df["close"].values[mask]; v = df["volume"].fillna(np.inf).values[mask]
    tw = lagged.values[mask]; fxa = fxa_full[mask]
    years = idx.year.values
    step_years = float((idx[1] - idx[0]) / pd.Timedelta(days=365.25))
    rng = np.random.default_rng(cfg.seed)
    taxcfg = cfg.tax if cfg.tax is not None else TaxConfig(enabled=False)
    ledger = TaxLedger(taxcfg)
    ftype = cfg.order_type
    fee = cost.fee_rate(ftype); oth = cost.other_rate()

    cash = cfg.capital_nok * (1 - cost.deposit_pct) - cost.deposit_fixed_nok
    initial = cash
    units = 0.0
    fees_total = 0.0; traded_total = 0.0
    trades: List[dict] = []
    rts: List[dict] = []
    tax_rows: List[dict] = []
    rt_open: Optional[dict] = None
    n = len(idx)
    eq = np.empty(n); un = np.empty(n); wt = np.empty(n)

    def do_sell(i, q, px_ref, reason, ref_factor):
        """Execute a sale of q units at reference price px_ref (already includes limit offset if any)."""
        nonlocal cash, units, fees_total, traded_total, rt_open
        notional_nok = q * px_ref * ref_factor * fxa[i]
        f_nok = notional_nok * (fee + oth)
        cash += notional_nok - f_nok
        gain = ledger.sell(int(years[i]), q, notional_nok - f_nok)
        units -= q
        fees_total += f_nok; traded_total += notional_nok
        trades.append(dict(ts=idx[i], side="sell", units=q, price_usd=px_ref * ref_factor, notional_nok=notional_nok,
                           fee_nok=f_nok, fx=fxa[i], realized_gain_nok=gain, reason=reason))
        if rt_open is not None:
            rt_open["pnl"] += gain
            if units <= EPS:
                rt_open.update(exit=idx[i]); rts.append(rt_open); rt_open = None
        return notional_nok - f_nok

    for i in range(n):
        yr = int(years[i])
        if i > 0:
            if cfg.cash_apr:
                cash *= (1 + cfg.cash_apr) ** step_years
            if yr != years[i - 1] and taxcfg.enabled:       # settle previous income year, pay now
                py = int(years[i - 1])
                due = ledger.settle_year(py)
                tax_rows.append(dict(year=py, realized_nok=ledger.realized.get(py, 0.0), tax_nok=due, paid_in=yr))
                cash -= due
                if cash < 0 and taxcfg.cash_drag and units > EPS:       # forced sale to fund the tax
                    short = -cash
                    px = o[i] * cost.market_price_factor(-1, 0.0, False)
                    q = min(units, short / (px * fxa[i] * (1 - fee - oth)) * 1.001)
                    do_sell(i, q, o[i], "tax_funding", cost.market_price_factor(-1, 0.0, False))
        hold_val = units * o[i] * fxa[i]
        eq_open = cash + hold_val
        w_cur = hold_val / eq_open if eq_open > 0 else 0.0
        w_t = tw[i]
        shock = cost.shock_threshold > 0 and abs(c[i] / o[i] - 1) > cost.shock_threshold
        side = 0
        if w_t <= 0 and units > EPS:
            side = -1
        elif abs(w_t - w_cur) > cfg.band:
            side = 1 if w_t > w_cur else -1
        if side != 0 and eq_open > 0:
            full_exit = side == -1 and w_t <= 0
            want_val = abs(w_t * eq_open - hold_val)
            if ftype == "limit":
                lim = o[i] * (1 - side * cfg.limit_offset_bps / 1e4)
                touched = (l[i] <= lim) if side == 1 else (h[i] >= lim)
                ff = cost.fill_fraction(rng) if touched else 0.0
                ref = lim
            else:
                ff = 1.0; ref = o[i]
            if ff > 0:
                q = units if full_exit else min(units if side == -1 else np.inf, want_val / (ref * fxa[i]))
                q = min(q * ff, cfg.max_participation * v[i]) if not (full_exit and ff == 1.0) else min(q, cfg.max_participation * v[i])
                part = q / v[i] if np.isfinite(v[i]) and v[i] > 0 else 0.0
                factor = cost.market_price_factor(side, part, shock) if ftype == "market" else 1.0
                if side == 1:                                   # affordability incl. fees and adverse price factor
                    q = min(q, cash / ((1 + fee + oth) * ref * factor * fxa[i]))
                if not (side == -1 and q >= units - EPS):       # full exits are not rounded (no dust)
                    q = np.floor(q / cfg.lot_step + 1e-9) * cfg.lot_step
                q = min(q, units) if side == -1 else q
                notional = q * ref * factor * fxa[i]
                if q > 0 and (full_exit or notional >= cfg.min_notional_nok):
                    if side == 1:
                        f_nok = notional * (fee + oth)
                        cash -= notional + f_nok
                        ledger.buy(q, notional + f_nok)
                        units += q
                        fees_total += f_nok; traded_total += notional
                        trades.append(dict(ts=idx[i], side="buy", units=q, price_usd=ref * factor, notional_nok=notional,
                                           fee_nok=f_nok, fx=fxa[i], realized_gain_nok=0.0, reason="signal"))
                        if rt_open is None:
                            rt_open = dict(entry=idx[i], exit=None, pnl=0.0, cost_nok=0.0)
                        rt_open["cost_nok"] += notional + f_nok
                    else:
                        do_sell(i, q, ref, "signal", factor)
        eq[i] = cash + units * c[i] * fxa[i]
        un[i] = units
        wt[i] = (units * c[i] * fxa[i]) / eq[i] if eq[i] > 0 else 0.0

    # ---- end: liquidation, latent tax --------------------------------------------------------------
    last_year = int(years[-1])
    if cfg.liquidate_at_end and units > EPS:
        part = units / v[-1] if np.isfinite(v[-1]) and v[-1] > 0 else 0.0
        f_sell = cost.market_price_factor(-1, part, False)
        gross_nok = units * c[-1] * f_sell * fxa[-1]
        f_nok = gross_nok * (cost.taker_fee + oth)
        net_liq = gross_nok - f_nok
        latent = ledger.latent_tax(last_year, net_liq)
        if rt_open is not None:
            rt_open["pnl"] += net_liq - ledger.basis; rt_open["exit"] = idx[-1]; rts.append(rt_open)
        liq_cash = cash + net_liq
    else:
        net_liq = 0.0; liq_cash = cash
        latent = ledger.latent_tax(last_year, 0.0) if units <= EPS else 0.0
        if units > EPS:
            latent = ledger.latent_tax(last_year, units * c[-1] * fxa[-1])
            liq_cash = cash + units * c[-1] * fxa[-1]
    # tax refund/due for unsettled last year is the latent tax (cash-based realised part is included in latent_tax)
    final_net = liq_cash - latent - (cost.withdraw_fixed_nok if cfg.liquidate_at_end else 0.0)
    tax_rows.append(dict(year=last_year, realized_nok=ledger.realized.get(last_year, 0.0), tax_nok=latent, paid_in="latent"))

    tdf = pd.DataFrame(trades) if trades else pd.DataFrame(columns=["ts", "side", "units", "price_usd", "notional_nok", "fee_nok", "fx", "realized_gain_nok", "reason"])
    rdf = pd.DataFrame(rts) if rts else pd.DataFrame(columns=["entry", "exit", "pnl", "cost_nok"])
    if len(rdf):
        rdf["ret"] = rdf["pnl"] / rdf["cost_nok"].replace(0, np.nan)
    eq_s = pd.Series(eq, idx, name="equity_nok")
    return BacktestResult(
        equity_nok=eq_s, equity_usd=pd.Series(eq / fxa, idx, name="equity_usd"),
        units=pd.Series(un, idx), weight=pd.Series(wt, idx), trades=tdf, round_trips=rdf,
        tax_table=pd.DataFrame(tax_rows), final_gross_nok=liq_cash, latent_tax_nok=latent, final_net_nok=final_net,
        initial_nok=initial, fees_nok=fees_total, traded_notional_nok=traded_total, fx_assumed=fx_assumed, config=cfg)
