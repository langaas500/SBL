import numpy as np, pandas as pd, pytest
from cre.costs import PRESETS, get_preset, CostModel
from cre.tax import TaxConfig, TaxLedger
from cre.splits import slice_split, TestLockedError, TestToken, purged_walk_forward, SPLITS, visible_until
from cre.registry import Registry
from cre.splits import TestAlreadyRunError


def test_presets_values():
    assert (PRESETS["firi"].maker_fee, PRESETS["firi"].taker_fee) == (0.007, 0.007)
    assert (PRESETS["kraken_base"].maker_fee, PRESETS["kraken_base"].taker_fee) == (0.004, 0.008)
    assert (PRESETS["kraken_10k"].maker_fee, PRESETS["kraken_10k"].taker_fee) == (0.0022, 0.0038)
    assert PRESETS["firi_stress"].delay_bars == 1 and PRESETS["firi_stress"].shock_spread_mult > 1
    assert PRESETS["firi_stress"].round_trip_bps() > PRESETS["firi"].round_trip_bps()


def test_price_factor_and_impact():
    c = CostModel(half_spread_bps=10, slippage_bps=5, impact_coef_bps=100, shock_spread_mult=3)
    assert c.market_price_factor(1) == pytest.approx(1.0015)
    assert c.market_price_factor(-1) == pytest.approx(0.9985)
    assert c.market_price_factor(1, 0.04) == pytest.approx(1 + (15 + 100 * 0.2) / 1e4)   # sqrt impact
    assert c.market_price_factor(1, 0, shock=True) == pytest.approx(1 + (30 + 5) / 1e4)


def test_tax_methods_differ():
    def run(method):
        L = TaxLedger(TaxConfig(method=method))
        L.buy(1, 100); L.buy(1, 200); L.buy(1, 300)
        return L.sell(2024, 1, 250)
    assert run("FIFO") == 150 and run("HIFO") == -50 and run("AVERAGE") == 50   # avg basis 200


def test_tax_loss_modes_and_rate():
    for mode, tax_y1, tax_y2 in [("carry_forward", 0.0, 0.22 * 50), ("credit", -0.22 * 100, 0.22 * 150), ("ignore", 0.0, 0.22 * 150)]:
        L = TaxLedger(TaxConfig(loss_mode=mode))
        L.realized[2023] = -100.0; L.realized[2024] = 150.0
        assert L.settle_year(2023) == pytest.approx(tax_y1)
        assert L.settle_year(2024) == pytest.approx(tax_y2)


def test_latent_tax_non_mutating():
    L = TaxLedger(TaxConfig()); L.buy(2, 200)
    assert L.latent_tax(2024, 300) == pytest.approx(0.22 * 100)
    assert L.units == 2 and L.realized == {}


def test_test_split_locked(df):
    with pytest.raises(TestLockedError):
        slice_split(df, "test")
    with pytest.raises(TestLockedError):
        visible_until(df, "test")
    with pytest.raises(TestLockedError):
        TestToken("x")
    assert slice_split(df, "train").index[-1] < pd.Timestamp("2022-01-01", tz="UTC")
    v = slice_split(df, "validation")
    assert v.index[0] == pd.Timestamp("2022-01-01", tz="UTC") and v.index[-1] == pd.Timestamp("2023-12-31", tz="UTC")
    assert visible_until(df, "validation").index[-1] < pd.Timestamp("2024-01-01", tz="UTC")


def test_one_shot_guard(tmp_path):
    reg = Registry(tmp_path / "r.jsonl")
    tok = reg.acquire_test_lock("h1")
    assert tok.hypothesis_id == "h1"
    with pytest.raises(TestAlreadyRunError):
        reg.acquire_test_lock("h1")
    reg.acquire_test_lock("h2")  # other ids unaffected


def test_walk_forward_purge_embargo():
    folds = list(purged_walk_forward(1000, n_splits=4, min_train=200, label_horizon=10, embargo=5))
    assert len(folds) == 4
    for tr, te in folds:
        assert tr.max() < te.min() - 10 - 5 + 1 and tr.max() + 15 <= te.min()
        assert len(set(tr) & set(te)) == 0
    assert folds[-1][1][-1] == 999


def test_registry_trials_append_only(tmp_path):
    reg = Registry(tmp_path / "r.jsonl")
    for p in ({"n": 1}, {"n": 2}, {"n": 2}):
        reg.log_run("h", "fam", p, "train", "firi", {}, {"sharpe_period": 0.01}, "abc", timestamp=1.0)
    reg.log_run("h2", "fam", {"n": 1}, "train", "firi", {}, {}, "abc", timestamp=2.0)
    assert reg.n_trials("fam") == 3
    n = len(reg.read())
    reg.log_run("h", "fam", {"n": 9}, "train", "firi", {}, {}, "abc")
    assert len(reg.read()) == n + 1 and reg.read()[0]["ts"] == 1.0
