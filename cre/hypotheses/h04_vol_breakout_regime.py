"""h04: ATR-channel volatility breakout with optional compression (squeeze) precondition and slow regime filter. See prereg."""
import numpy as np
import pandas as pd

from . import Hypothesis

HYPOTHESIS = Hypothesis(
    id="h04_vol_breakout_regime", family="volbreak",
    description="Long when close > SMA(N)+k*ATR(N) (optionally after a vol squeeze, and above SMA(R)); exit when close < SMA(N) "
                "or regime fails. Long/flat, no leverage.",
    expected_sign=+1,
    param_grid={"N": [20, 50], "k": [1.0, 2.0], "R": [0, 200], "squeeze": [0, 1]},
    assets=["BTC", "ETH"], interval="1d")

VOL_WIN = 20
Q_WIN = 250
Q = 0.25


def _components(df: pd.DataFrame, p: dict):
    N = int(p["N"])
    c, h, l = df["close"], df["high"], df["low"]
    pc = c.shift(1)
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1, skipna=False)
    mid = c.rolling(N).mean()
    atr = tr.rolling(N).mean()
    R = int(p["R"])
    regime = (c > c.rolling(R).mean()) if R > 0 else pd.Series(True, index=df.index)
    regime = regime & (c.rolling(R).mean().notna() if R > 0 else True)
    if int(p["squeeze"]):
        vol = c.pct_change().rolling(VOL_WIN).std()
        flag = (vol <= vol.rolling(Q_WIN).quantile(Q)) & vol.notna() & vol.rolling(Q_WIN).quantile(Q).notna()
        sq = flag.astype(float).rolling(N).max() > 0
    else:
        sq = pd.Series(True, index=df.index)
    return c, mid, atr, regime.astype(bool), sq.astype(bool)


def signal(df: pd.DataFrame, params: dict) -> pd.Series:
    c, mid, atr, regime, sq = _components(df, params)
    k = float(params["k"])
    cv, mv, av, rv, sv = c.values, mid.values, atr.values, regime.values, sq.values
    out = np.zeros(len(df))
    inpos = False
    for t in range(len(df)):
        if not (np.isfinite(cv[t]) and np.isfinite(mv[t]) and np.isfinite(av[t])):
            inpos = False
        elif inpos:
            if cv[t] < mv[t] or not rv[t]:
                inpos = False
        else:
            if cv[t] > mv[t] + k * av[t] and rv[t] and sv[t]:
                inpos = True
        out[t] = 1.0 if inpos else 0.0
    return pd.Series(out, index=df.index)
