"""Independent skeptic re-implementation helpers (no import of cre.*). Reads parquet directly, hard-truncates at 2023-12-31."""
import numpy as np, pandas as pd
D = '/home/user/SBL/data/spot_daily_wide'
END = pd.Timestamp('2023-12-31', tz='UTC')
START = pd.Timestamp('2018-01-01', tz='UTC')
CAL = pd.date_range(START, END, freq='1D', tz='UTC')
COST = 0.009

def load(asset):
    """Binance {A}USDT 1d; before first Binance bar, CoinMetrics PriceUSD (fallback ReferenceRateUSD) close only."""
    try:
        b = pd.read_parquet(f'{D}/binance/{asset}USDT.parquet')[['open','high','low','close']]
    except FileNotFoundError:
        b = None
    cm = pd.read_parquet(f'{D}/coinmetrics/{asset.lower()}.parquet')
    c = cm['PriceUSD'].fillna(cm['ReferenceRateUSD']) if 'ReferenceRateUSD' in cm else cm['PriceUSD']
    c = c.dropna()
    if b is None:
        df = pd.DataFrame({'close': c})
    else:
        pre = c[c.index < b.index[0]]
        df = pd.concat([pd.DataFrame({'close': pre}), b]).sort_index()
    df = df[~df.index.duplicated(keep='last')]
    df = df.loc[:END]            # hard truncation
    assert df.index.max() <= END
    for k in ('open','high','low'):
        if k not in df: df[k] = np.nan
    df['high'] = df['high'].fillna(df['close']); df['low'] = df['low'].fillna(df['close'])
    return df

def net_from_weights(W, c, cost=COST):
    """W: Series/DataFrame of weights HELD over day t (already lagged). c: close. Returns net daily return on CAL."""
    r = c.pct_change().reindex(CAL)
    W = W.reindex(CAL).fillna(0.0)
    if isinstance(W, pd.Series):
        gross = (W * r.fillna(0)); to = W.diff().abs().fillna(W.abs())
    else:
        gross = (W.mul(r.fillna(0), axis=0)).sum(axis=1); to = W.diff().abs().fillna(W.abs()).sum(axis=1)
    return gross - to * cost

def sharpe(x): return float(x.mean() / x.std(ddof=1) * np.sqrt(365))

def hyst(enter, exit_):
    s = False; out = np.zeros(len(enter))
    for i,(e,x) in enumerate(zip(enter, exit_)):
        s = (s and not x) or e
        out[i] = s
    return out
