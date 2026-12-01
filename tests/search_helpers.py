"""Synthetic worlds for the search-infrastructure tests (no files on disk, no network)."""
import numpy as np
import pandas as pd

from cre.search.base import Family, SearchData, TrialSet, grid, lag1, search_calendar


def make_data(end="2023-12-31", start="2016-01-01", seed=1, vol=0.035, drift=0.0, extra_assets=("ETH",), phase_end=None):
    idx = pd.date_range(start, phase_end or end, freq="1D", tz="UTC")
    rng = np.random.default_rng(seed)
    out = {}
    for k, a in enumerate(("BTC",) + tuple(extra_assets)):
        r = rng.normal(drift, vol, len(idx))
        c = 1000.0 * np.exp(np.cumsum(r))
        o = np.concatenate([[1000.0], c[:-1]])
        out[a] = pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.01, "low": np.minimum(o, c) * 0.99, "close": c,
                               "volume": 1e3}, index=idx)
    return out


class NoiseFamily(Family):
    """N zero-edge configs independent of data (returns directly from the calendar)."""
    def __init__(self, name="calendar_flow", n=200, seed=7, sigma=0.02):
        self.name, self.n, self.seed, self.sigma = name, n, seed, sigma

    def generate(self, data):
        cal = search_calendar()
        rng = self.rng()
        g = self.sigma * rng.standard_normal((len(cal), self.n))
        params = [dict(i=i) for i in range(self.n)]
        return TrialSet.from_gross(self.name, g, np.zeros_like(g), np.ones_like(g), params, cal, seed=self.seed)


class PlantedFamily(NoiseFamily):
    """Noise configs plus ONE config with a real edge (annualised Sharpe ~ 3.5)."""
    def __init__(self, name="calendar_flow", n=200, seed=7, edge_sr_ann=3.5, sigma=0.02):
        super().__init__(name, n, seed, sigma); self.edge = edge_sr_ann

    def generate(self, data):
        cal = search_calendar()
        rng = self.rng()
        g = self.sigma * rng.standard_normal((len(cal), self.n))
        g[:, 3] += self.sigma * self.edge / np.sqrt(365.0)
        params = [dict(i=i) for i in range(self.n)]
        return TrialSet.from_gross(self.name, g, np.zeros_like(g), np.ones_like(g), params, cal, seed=self.seed)


class TrendFamily(Family):
    """SMA(n) long/flat on BTC via from_weights (real, causal, vectorised)."""
    name = "trend"
    LOOKBACKS = [5, 10, 20, 50, 100, 200]

    def _w(self, data):
        c = data.close["BTC"]
        return np.stack([lag1((c > c.rolling(n).mean()).astype(float)).fillna(0.0).to_numpy() for n in self.LOOKBACKS], axis=1)

    def generate(self, data):
        r = data.returns["BTC"]
        return TrialSet.from_weights(self.name, r, self._w(data), [dict(n=n) for n in self.LOOKBACKS], seed=self.seed)

    def weights_for(self, data, config_id):
        i = int(config_id.split(":")[1])
        n = self.LOOKBACKS[i]
        c = data.close["BTC"]
        return pd.DataFrame({"BTC": lag1((c > c.rolling(n).mean()).astype(float)).fillna(0.0)})


class LookAheadFamily(TrendFamily):
    name = "momentum_vol"

    def generate(self, data):
        r = data.returns["BTC"]
        c = data.close["BTC"]
        w = np.stack([(c > c.rolling(21, center=True, min_periods=1).mean()).astype(float).to_numpy()], axis=1)   # centred window = look-ahead
        return TrialSet.from_weights(self.name, r, w, [dict(n=0)], seed=self.seed)
