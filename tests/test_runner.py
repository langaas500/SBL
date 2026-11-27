import json, types
import numpy as np, pandas as pd, pytest
from cre.runner import Runner, NonCausalSignal, assert_causal
from cre.prereg import PreregMissing
from cre.registry import Registry
from cre.splits import TestAlreadyRunError
from cre.hypotheses import Hypothesis
from conftest import make_ohlcv

PREREG = '''# test
```json
{"selection_metric": "sharpe", "criteria_cost_preset": "kraken_base",
 "validation_criteria": %s, "test_criteria": %s}
```
'''


def hyp(hid, sig, grid=None, family="fam"):
    m = types.ModuleType(hid)
    m.HYPOTHESIS = Hypothesis(id=hid, family=family, description="t", expected_sign=1, param_grid=grid or {"n": [10, 20]}, assets=["BTC"], interval="1d")
    m.signal = sig
    return m


def sma_sig(df, p):
    return (df.close > df.close.rolling(p["n"]).mean()).astype(float)


@pytest.fixture
def env(tmp_path):
    pre = tmp_path / "prereg"; pre.mkdir()
    data = make_ohlcv(drift=0.001)
    fxl = lambda idx: pd.Series(10.0, index=idx)
    mk = lambda: Runner(Registry(tmp_path / "reg.jsonl"), pre, tmp_path / "res", lambda a, i: data, fxl, n_boot=50)
    return dict(pre=pre, tmp=tmp_path, mk=mk, data=data)


def write_prereg(env, hid, val, test):
    (env["pre"] / f"{hid}.md").write_text(PREREG % (json.dumps(val), json.dumps(test)))


def test_refuses_without_prereg(env):
    with pytest.raises(PreregMissing):
        env["mk"]().run(hyp("hx", sma_sig))


def test_full_pipeline_and_one_shot(env):
    write_prereg(env, "hp", {"min_sharpe": -10}, {"min_net_cagr": -1.0, "min_dsr": 0.0})
    r = env["mk"]()
    m = hyp("hp", sma_sig)
    out = r.run(m)
    assert "TEST_PASSED" in out["verdict"]
    assert (env["tmp"] / "res" / "hp.json").exists() and (env["tmp"] / "res" / "hp.md").exists()
    t = out["stages"]["test"]
    assert set(t["presets"]) >= {"firi", "kraken_base", "firi_stress", "kraken_stress"}
    d = t["presets"]["firi"]["BTC"]
    assert {"strategy", "buy_hold", "vol_matched_bh", "cash", "bootstrap_ci_95", "dsr"} <= set(d)
    reg = Registry(env["tmp"] / "reg.jsonl")
    assert reg.has_test_run("hp") and reg.n_trials("fam") == 2
    assert {x["split"] for x in reg.read() if x["kind"] == "run"} == {"train", "validation", "test"}
    with pytest.raises(TestAlreadyRunError):
        env["mk"]().run(m)                      # second TEST run for same hypothesis id must raise


def test_failed_validation_never_touches_test(env):
    write_prereg(env, "hf", {"min_sharpe": 5.0}, {"min_net_cagr": 0.0})
    out = env["mk"]().run(hyp("hf", sma_sig))
    assert out["verdict"].startswith("NO_PROFITABLE_STRATEGY") and "test" not in out["stages"]
    reg = Registry(env["tmp"] / "reg.jsonl")
    assert not reg.has_test_run("hf") and all(x.get("split") != "test" for x in reg.read())


def test_test_stage_can_fail(env):
    write_prereg(env, "ht", {"min_sharpe": -10}, {"min_net_cagr": 5.0, "min_dsr": 0.99})
    out = env["mk"]().run(hyp("ht", sma_sig))
    assert out["verdict"].startswith("NO_PROFITABLE_STRATEGY: passed validation")


def test_noncausal_signal_rejected(env):
    write_prereg(env, "hn", {"min_sharpe": -10}, {})
    cheat = lambda df, p: (df.close.shift(-1) > df.close).astype(float)
    with pytest.raises(NonCausalSignal):
        env["mk"]().run(hyp("hn", cheat))


def test_train_view_has_no_test_rows(env):
    seen = {}
    def spy(df, p):
        seen.setdefault("max", []).append(df.index.max())
        return pd.Series(1.0, index=df.index)
    write_prereg(env, "hs", {"min_sharpe": 99}, {})
    env["mk"]().run(hyp("hs", spy, {"n": [1]}))      # fails validation -> test never evaluated
    assert max(seen["max"]) < pd.Timestamp("2024-01-01", tz="UTC")


def test_prereg_change_flagged(env):
    write_prereg(env, "hm", {"min_sharpe": 99}, {})
    env["mk"]().run(hyp("hm", sma_sig))
    p = env["pre"] / "hm.md"; p.write_text(p.read_text() + "\nedited later\n")
    out = env["mk"]().run(hyp("hm", sma_sig))
    assert out["prereg_modified_since_first"] is True and not out["prereg_first_seen"]


def test_real_h00_module_importable():
    from cre.hypotheses import h00_buy_and_hold_sanity as h
    df = make_ohlcv()
    assert (h.signal(df, {"w": 1.0}) == 1.0).all() and h.HYPOTHESIS.id == "h00_buy_and_hold_sanity"
