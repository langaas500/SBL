import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
import pandas as pd
import pytest


def make_ohlcv(start="2017-01-01", end="2025-06-30", seed=1, drift=0.0005, vol=0.03, p0=1000.0, freq="1D"):
    idx = pd.date_range(start, end, freq=freq, tz="UTC")
    rng = np.random.default_rng(seed)
    r = rng.normal(drift, vol, len(idx))
    close = p0 * np.exp(np.cumsum(r))
    open_ = np.concatenate([[p0], close[:-1]])
    hi = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.005, len(idx))))
    lo = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.005, len(idx))))
    vol_ = rng.uniform(1e3, 5e3, len(idx))
    return pd.DataFrame({"open": open_, "high": hi, "low": lo, "close": close, "volume": vol_}, index=idx)


@pytest.fixture
def df():
    return make_ohlcv()


@pytest.fixture
def fx(df):
    s = pd.Series(10.0, index=df.index); s.attrs["fx_assumed"] = True
    return s
