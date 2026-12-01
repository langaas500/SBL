import json
import shutil

import numpy as np
import pandas as pd
import pytest

from cre.registry import Registry
from cre.splits import TestAlreadyRunError
from cre.tax import TaxConfig
from cre.search import base as B
from cre.search import runner as RN
from cre.search.taxsim import simulate_after_tax
from search_helpers import LookAheadFamily, NoiseFamily, PlantedFamily, TrendFamily, make_data

SMALL_ONC = dict(max_k=40, dim=30)


def _run(tmp_path, fams, **kw):
    data = B.SearchData(make_data())
    return RN.run_search(names=list(fams), store_dir=tmp_path / "s", results_dir=tmp_path / "res", registry_path=tmp_path / "r.jsonl",
                         data=data, families=fams, B=300, onc_kwargs=SMALL_ONC, causality_cuts=("2021-06-30",), **kw)


def test_planted_edge_detected_end_to_end(tmp_path):
    fams = {"calendar_flow": PlantedFamily("calendar_flow", n=150), "trend": TrendFamily(),
            "ml_combo": NoiseFamily("ml_combo", n=150, seed=3)}
    res = _run(tmp_path, fams)
    assert res["finalists"] == ["calendar_flow:00003"]
    assert res["status"]["calendar_flow"]["status"] == "OK" and res["status"]["calendar_flow"]["causality_cuts_checked"]
    a = res["analysis"]
    assert a["N_raw"] == 150 + 6 + 150 and a["tests"]["spa_p_consistent"] < 0.05 and a["pbo"]["pbo"] < 0.5
    md = (tmp_path / "res" / "MASTER_search.md").read_text()
    assert "Finalists" in md and "calendar_flow:00003" in md and "PBO" in md
    js = json.loads((tmp_path / "res" / "MASTER_search.json").read_text())
    assert js["finalists"] == ["calendar_flow:00003"] and js["prereg"]["sha256"]
    assert (tmp_path / "res" / "MASTER_search_configs.parquet").exists()
    # declared families that did not run are reported, not hidden
    rows = [l for l in md.splitlines() if l.startswith("| trend") or l.startswith("| vol_regime")]
    assert any("vol_regime" in l and "NOT_RUN" in l for l in md.splitlines())
    reg = Registry(tmp_path / "r.jsonl")
    assert B.search_n_trials(reg) == 306
    assert any(r["kind"] == "search_analysis" for r in reg.read())


def test_pure_noise_gives_null_result_plainly(tmp_path):
    fams = {"calendar_flow": NoiseFamily("calendar_flow", n=200, seed=21), "trend": TrendFamily(), "ml_combo": NoiseFamily("ml_combo", n=100, seed=22)}
    res = _run(tmp_path, fams)
    assert res["finalists"] == []
    assert res["verdict"].startswith("NULL RESULT: zero finalists") and "TEST split is NOT opened" in res["verdict"]
    md = (tmp_path / "res" / "MASTER_search.md").read_text()
    assert "Zero finalists" in md
    # TEST phase refuses to open with zero finalists and leaves the registry untouched
    out = RN.run_test_phase(tmp_path / "res" / "MASTER_search.json", store_dir=tmp_path / "s", results_dir=tmp_path / "res",
                            registry_path=tmp_path / "r.jsonl")
    assert out["verdict"].startswith("TEST NOT OPENED")
    assert not any(r["kind"] == "test_lock" for r in Registry(tmp_path / "r.jsonl").read())


def test_failed_family_is_reported_not_hidden(tmp_path):
    fams = {"calendar_flow": NoiseFamily("calendar_flow", n=60), "momentum_vol": LookAheadFamily()}
    res = _run(tmp_path, fams)
    assert res["status"]["momentum_vol"]["status"] == "ERROR" and "look-ahead" in res["status"]["momentum_vol"]["error"]
    assert res["status"]["calendar_flow"]["status"] == "OK"
    assert res["analysis"]["N_raw"] == 60                      # the failing family contributes no stored matrix but is flagged
    assert "ERROR" in (tmp_path / "res" / "MASTER_search.md").read_text()
    # a family whose module does not exist is MISSING, reported as such
    res2 = RN.run_search(names=["vol_regime"], store_dir=tmp_path / "s2", results_dir=tmp_path / "res2", registry_path=tmp_path / "r2.jsonl",
                         data=B.SearchData(make_data()), package="cre.search.nonexistent_pkg")
    assert res2["status"]["vol_regime"]["status"] == "MISSING" and res2["verdict"].startswith("NO_DATA")


def test_amendment_counts_as_extra_trials(tmp_path):
    data = B.SearchData(make_data())
    f = NoiseFamily("calendar_flow", n=80, seed=5)
    kw = dict(names=["calendar_flow"], store_dir=tmp_path / "s", results_dir=tmp_path / "res", registry_path=tmp_path / "r.jsonl",
              data=data, families={"calendar_flow": f}, B=200, onc_kwargs=SMALL_ONC, causality_cuts=())
    r1 = RN.run_search(**kw)
    assert r1["analysis"]["N_raw"] == 80
    f2 = NoiseFamily("calendar_flow", n=80, seed=6)               # "amended" grid: different params (hashes) -> new trials
    orig = f2.generate
    def gen(d):
        ts = orig(d); ts.meta["param_hash"] = [f"v2_{i}" for i in range(ts.n)]; return ts
    f2.generate = gen
    kw["families"] = {"calendar_flow": f2}
    r2 = RN.run_search(**kw)
    assert r2["analysis"]["N_raw"] == 160 and r2["store_info"]["calendar_flow"]["n_extra"] == 80


def test_modified_prereg_flagged_as_amendment(tmp_path):
    p = tmp_path / "MASTER_search.md"; shutil.copy(B.MASTER_PREREG, p)
    fams = {"calendar_flow": NoiseFamily("calendar_flow", n=30)}
    data = B.SearchData(make_data())
    kw = dict(names=["calendar_flow"], store_dir=tmp_path / "s", results_dir=tmp_path / "res", registry_path=tmp_path / "r.jsonl", prereg_path=p,
              data=data, families=fams, B=100, onc_kwargs=SMALL_ONC, causality_cuts=())
    assert RN.run_search(**kw)["prereg"]["modified_since_first"] is False
    p.write_text(p.read_text() + "\n<!-- edited -->\n")
    r = RN.run_search(**kw)
    assert r["prereg"]["modified_since_first"] is True and "AMENDMENT" in (tmp_path / "res" / "MASTER_search.md").read_text()


def test_search_refuses_test_phase_data(tmp_path):
    reg = Registry(tmp_path / "r.jsonl")
    tok = reg.acquire_test_lock("zzz")
    d = B.SearchData(make_data(end="2025-06-30"), phase="test", token=tok)
    with pytest.raises(B.SearchDisciplineError):
        RN.run_search(names=["calendar_flow"], store_dir=tmp_path / "s", results_dir=tmp_path / "res", registry_path=tmp_path / "r2.jsonl", data=d,
                      families={"calendar_flow": NoiseFamily(n=5)})


def test_undeclared_family_rejected(tmp_path):
    with pytest.raises(ValueError):
        RN.run_search(names=["secret_alpha"], store_dir=tmp_path / "s", results_dir=tmp_path / "res", registry_path=tmp_path / "r.jsonl",
                      data=B.SearchData(make_data()))


def test_calibration_section_in_report(tmp_path):
    fams = {"calendar_flow": NoiseFamily("calendar_flow", n=60)}
    cal = [dict(name="iid_small", N=40, n_rep=40, kind="iid", structure="independent")]
    res = _run(tmp_path, fams, calibration=cal)
    assert "iid_small" in res["calibration"] and "rule_fpr_iid" in res["calibration"]
    assert "Null calibration" in (tmp_path / "res" / "MASTER_search.md").read_text()


# ---------------------------------------------------------------------------------------------------------------------
def test_taxsim_buy_and_hold_known_numbers():
    idx = pd.date_range("2024-01-01", "2024-12-31", tz="UTC")
    close = pd.DataFrame({"BTC": np.linspace(100.0, 200.0, len(idx) + 1)[1:]}, index=idx)
    close.loc[idx[0] - pd.Timedelta(days=1)] = 100.0
    close = close.sort_index()
    W = pd.DataFrame({"BTC": 1.0}, index=idx)
    r0 = simulate_after_tax(W, close, 0.0, TaxConfig(rate=0.22, method="FIFO", enabled=True))
    assert r0["terminal_after_tax"] == pytest.approx(1 + 0.78 * (200 / 100 - 1), rel=1e-6)          # 22% latent tax on the doubling
    assert r0["total_return"] == pytest.approx(0.78 * (close["BTC"].iloc[-1] / 100 - 1), rel=1e-6)
    off = simulate_after_tax(W, close, 0.0, TaxConfig(enabled=False))
    assert off["total_return"] == pytest.approx(close["BTC"].iloc[-1] / 100 - 1, rel=1e-6) and off["latent_tax"] == 0
    c = simulate_after_tax(W, close, 0.009, TaxConfig(enabled=False))
    assert c["total_return"] < off["total_return"] and c["fees"] > 0                           # costs bite (entry + liquidation)


def test_taxsim_realised_gain_paid_next_year_and_loss_carry():
    idx = pd.date_range("2023-11-01", "2024-03-01", tz="UTC")
    px = np.where(idx < pd.Timestamp("2023-12-15", tz="UTC"), 100.0 + np.arange(len(idx)), 50.0)
    close = pd.DataFrame({"BTC": px}, index=idx)
    w = pd.DataFrame({"BTC": np.where((idx > pd.Timestamp("2023-11-02", tz="UTC")) & (idx < pd.Timestamp("2023-12-10", tz="UTC")), 1.0, 0.0)}, index=idx)
    r = simulate_after_tax(w.iloc[1:], close, 0.0, TaxConfig(rate=0.22, method="FIFO", enabled=True))
    assert r["tax_paid"] > 0 and r["latent_tax"] == 0                                           # sold in 2023, tax paid on 1 Jan 2024
    pre = simulate_after_tax(w.iloc[1:], close, 0.0, TaxConfig(enabled=False))
    assert r["terminal_after_tax"] == pytest.approx(pre["terminal_after_tax"] - r["tax_paid"])
    # loss: sold at a lower price -> no tax with carry-forward
    px2 = np.where(idx < pd.Timestamp("2023-12-01", tz="UTC"), 100.0, 60.0)
    cl = pd.DataFrame({"BTC": px2}, index=idx)
    r2 = simulate_after_tax(w.iloc[1:], cl, 0.0, TaxConfig(rate=0.22, method="FIFO", enabled=True))
    assert r2["tax_paid"] == 0


def _craft_finalist_run(tmp_path, fam, n_final=1):
    """Search-phase matrix stored for the trend family + a saved analysis naming a finalist; then the TEST phase."""
    data = B.SearchData(make_data())
    reg = Registry(tmp_path / "r.jsonl")
    ts = fam.generate(data)
    B.save_trialset(ts, tmp_path / "s", reg)
    saved = tmp_path / "res" / "MASTER_search.json"
    saved.parent.mkdir(parents=True, exist_ok=True)
    saved.write_text(json.dumps({"finalists": ["trend:00002"][:n_final]}))
    return saved


def test_test_phase_one_shot_with_tax_and_integrity(tmp_path):
    fam = TrendFamily()
    saved = _craft_finalist_run(tmp_path, fam)
    raw = make_data(end="2025-06-30", seed=1)
    loader = lambda tok: B.SearchData(raw, phase="test", token=tok)
    kw = dict(store_dir=tmp_path / "s", results_dir=tmp_path / "res", registry_path=tmp_path / "r.jsonl", families={"trend": fam}, data_loader=loader)
    out = RN.run_test_phase(saved, **kw)
    r = out["results"][0]
    assert r["integrity_max_abs_diff"] < 1e-9, r
    assert "error" not in r and r["n_days"] == len(pd.date_range("2024-01-01", "2025-06-30"))
    assert r["crit"].keys() == {"positive_after_tax", "beats_vm_after_tax", "sharpe_beats_vm", "bootstrap_p_below_alpha"}
    assert out["alpha_bonferroni"] == pytest.approx(0.05) and r["passed"] == all(r["crit"].values())
    assert r["after_tax_total_return"] <= r["pre_tax_net_total_return"] + 1e-12
    assert (tmp_path / "res" / "MASTER_search_TEST.md").exists()
    locks = [x["hypothesis_id"] for x in Registry(tmp_path / "r.jsonl").read() if x["kind"] == "test_lock"]
    assert "MASTER_search::trend:00002" in locks and "MASTER_search::TEST_PHASE" in locks
    with pytest.raises(TestAlreadyRunError):                      # a second TEST run is impossible
        RN.run_test_phase(saved, **kw)


def test_test_phase_integrity_failure_blocks_finalist(tmp_path):
    fam = TrendFamily()
    saved = _craft_finalist_run(tmp_path, fam)
    class Wrong(TrendFamily):
        def weights_for(self, data, config_id):
            w = super().weights_for(data, config_id); return w.shift(2).fillna(0.0)       # does not reproduce the searched returns
    raw = make_data(end="2025-06-30", seed=1)
    out = RN.run_test_phase(saved, store_dir=tmp_path / "s", results_dir=tmp_path / "res", registry_path=tmp_path / "r.jsonl",
                            families={"trend": Wrong()}, data_loader=lambda tok: B.SearchData(raw, phase="test", token=tok))
    assert out["results"][0]["passed"] is False and "integrity" in out["results"][0]["error"]


def test_test_phase_aborts_if_prereg_amended(tmp_path):
    fam = TrendFamily()
    saved = _craft_finalist_run(tmp_path, fam)
    reg = Registry(tmp_path / "r.jsonl"); reg.append(dict(kind="prereg", hypothesis_id="MASTER_search", sha256="0" * 64))
    out = RN.run_test_phase(saved, store_dir=tmp_path / "s", results_dir=tmp_path / "res", registry_path=tmp_path / "r.jsonl", families={"trend": fam})
    assert out["verdict"].startswith("ABORTED")
    assert not any(r["kind"] == "test_lock" for r in reg.read())


def test_api_summary_and_cli_api(capsys):
    assert RN.main(["--api"]) == 0
    out = capsys.readouterr().out
    assert "FAMILY AUTHOR API" in out and "generate" in out and "weights_for" in out
