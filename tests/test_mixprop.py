"""Tests with hand-calculated numbers. Run with:  python -m pytest -q"""
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

from mixprop.batch import batch
from mixprop.cli import main
from mixprop.compare import SELECTOR_COLUMNS, compare, selector_frame
from mixprop.design import design_table, load_design, proportion
from mixprop.limits import check_limits, load_limits

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = str(ROOT / "examples" / "design.yaml")
LIMITS = {"max_replacement_pct": {"fly_ash": 25, "slag": 50, "silica_fume": 10, "total_scm": 50,
                                  "fly_ash_plus_silica_fume": 35},
          "warn_bounds": {"w_cm": [0.30, 0.50], "cementitious_kg_m3": [300, 500]}}


def base(**changes):
    d = {"mix_id": "t", "water": 160, "w_cm": 0.40, "air_pct": 6.0, "coarse_bulk_volume": 0.65,
         "coarse_dry_rodded_density": 1600, "slag_pct": 25, "abs_coarse_pct": 1.0, "abs_fine_pct": 1.5,
         "sg_cement": 3.15, "sg_slag": 2.90, "sg_fly_ash": 2.40, "sg_silica_fume": 2.20,
         "sg_coarse": 2.68, "sg_fine": 2.64, "min_fine_volume_m3": 0.15}
    d.update(changes)
    return d


def test_design_matches_hand_calculation():
    r = proportion(base())
    # Binder: 160 / 0.40 = 400 kg; 25 % slag = 100 kg; cement = 300 kg.
    assert r["cementitious"] == pytest.approx(400.0)
    assert r["mass"]["slag"] == pytest.approx(100.0) and r["mass"]["cement"] == pytest.approx(300.0)
    # Coarse: 0.65 x 1600 = 1040 kg oven-dry; x 1.01 = 1050.4 kg SSD; / 2680 = 0.39194 m3.
    assert r["mass"]["coarse"] == pytest.approx(1050.4)
    v = r["volume"]
    assert v["cement"] == pytest.approx(0.095238, abs=1e-6)     # 300 / 3150
    assert v["slag"] == pytest.approx(0.034483, abs=1e-6)       # 100 / 2900
    assert v["water"] == pytest.approx(0.160) and v["air"] == pytest.approx(0.060)
    assert v["coarse"] == pytest.approx(0.391940, abs=1e-6)
    # Fine by difference: 1 - 0.741661 = 0.258339 m3; x 2640 = 682.0 kg.
    assert v["fine"] == pytest.approx(0.258339, abs=1e-6)
    assert r["mass"]["fine"] == pytest.approx(682.02, abs=0.01)
    assert sum(v.values()) == pytest.approx(1.0, abs=1e-12)
    assert r["density"] == pytest.approx(160 + 400 + 1050.4 + 682.02, abs=0.01)   # 2292.4 kg/m3
    assert r["paste_volume"] == pytest.approx(0.289721, abs=1e-6)
    assert r["mortar_fraction"] == pytest.approx(0.608060, abs=1e-6)
    assert r["w_cm"] == pytest.approx(0.40)
    table = design_table(r)
    assert table["volume_m3"].iloc[-1] == pytest.approx(1.0)
    assert "Fly ash" not in list(table["material"])     # unused SCMs are not listed


def test_coarse_aggregate_given_directly_in_kg():
    d = base(coarse_aggregate_ssd=1050.4)
    del d["coarse_bulk_volume"], d["coarse_dry_rodded_density"]
    assert proportion(d)["mass"]["fine"] == pytest.approx(proportion(base())["mass"]["fine"])


@pytest.mark.parametrize("changes, message", [
    ({"coarse_bulk_volume": 1.10}, "No volume is left"),          # coarse alone is 0.66 m3
    ({"coarse_bulk_volume": 0.95}, "plausibility floor"),         # leaves about 0.08 m3
    ({"coarse_aggregate_ssd": 1000}, "not both"),
    ({"w_cm": 0}, "greater than zero"),
    ({"slag_pct": 70, "fly_ash_pct": 40}, "no more than 100"),
    ({"water": "wet"}, "must be a number"),
    ({"abs_fine_pct": None}, "needs a value for 'abs_fine_pct'"),
])
def test_bad_designs_are_rejected(changes, message):
    with pytest.raises(ValueError, match=message):
        proportion(base(**changes))


def test_moisture_correction_wet_and_dry():
    r = proportion(base())
    table, lines = batch(r, 0.030, mc_coarse_pct=0.5, mc_fine_pct=5.0)
    t = table.set_index("material")
    # Coarse is drier than SSD: 31.512 / 1.01 = 31.200 kg oven-dry; x 1.005 = 31.356 kg; free water -0.156 kg.
    assert t.loc["Coarse aggregate", "batch_kg"] == pytest.approx(31.356, abs=1e-3)
    assert t.loc["Coarse aggregate", "correction_kg"] == pytest.approx(-0.156, abs=1e-3)
    # Fine is wetter: 20.4605 / 1.015 = 20.158 kg oven-dry; x 1.05 = 21.166 kg; free water +0.706 kg.
    assert t.loc["Fine aggregate", "batch_kg"] == pytest.approx(21.166, abs=1e-3)
    # Water to add: 4.800 + 0.156 - 0.706 = 4.250 kg.
    assert t.loc["Water to add", "batch_kg"] == pytest.approx(4.250, abs=1e-3)
    assert t.loc["Total", "batch_kg"] == pytest.approx(t.loc["Total", "ssd_kg"])      # mass conserved
    assert t.loc["Total", "ssd_kg"] == pytest.approx(r["density"] * 0.030)
    assert t.loc["Total", "correction_kg"] == pytest.approx(0.0, abs=1e-9)
    assert lines[-1].endswith("= 0.400")                                              # w/cm preserved


def test_moisture_correction_directions_and_ssd_default():
    r = proportion(base())
    water = lambda **mc: batch(r, 1.0, **mc)[0].set_index("material").loc["Water to add", "batch_kg"]
    assert water() == pytest.approx(160.0)                                  # SSD aggregates: no correction
    assert water(mc_coarse_pct=0.0, mc_fine_pct=0.0) > 160.0                # oven-dry aggregates need more water
    assert water(mc_coarse_pct=3.0, mc_fine_pct=6.0) < 160.0                # wet aggregates need less
    # Oven-dry: extra water equals the absorption capacity, 1040 x 0.01 + (682.02 / 1.015) x 0.015.
    assert water(mc_coarse_pct=0.0, mc_fine_pct=0.0) == pytest.approx(160 + 10.4 + 10.079, abs=0.01)
    with pytest.raises(ValueError):
        batch(r, 0)
    with pytest.raises(ValueError, match="negative"):
        batch(r, 1.0, mc_fine_pct=40.0)


def test_limits_at_the_boundaries():
    def statuses(**pct):
        table = check_limits(proportion(base(**{"slag_pct": 0, **pct})), LIMITS)[0]
        return dict(zip(table["check"], table["status"]))
    assert set(statuses(slag_pct=50).values()) == {"PASS"}                       # exactly at the limit passes
    assert statuses(slag_pct=50.1)["Slag cement"] == "FAIL"
    assert statuses(fly_ash_pct=25)["Fly ash or other pozzolans"] == "PASS"
    assert statuses(fly_ash_pct=26)["Fly ash or other pozzolans"] == "FAIL"
    assert statuses(silica_fume_pct=10)["Silica fume"] == "PASS"
    assert statuses(silica_fume_pct=10.5)["Silica fume"] == "FAIL"
    s = statuses(fly_ash_pct=25, silica_fume_pct=10)                             # 35 % together: at the limit
    assert s["Total of fly ash and silica fume"] == "PASS"
    s = statuses(slag_pct=35, fly_ash_pct=20)                                    # each within, total 55 % > 50 %
    assert s["Slag cement"] == "PASS" and s["Total of fly ash, slag and silica fume"] == "FAIL"


def test_limits_warnings_do_not_fail():
    table, warnings = check_limits(proportion(base(w_cm=0.55)), LIMITS)      # cementitious = 290.9 kg/m3
    assert len(warnings) == 2 and (table["status"] == "PASS").all()
    assert check_limits(proportion(base()), LIMITS)[1] == []
    shipped = load_limits()["max_replacement_pct"]
    assert shipped == LIMITS["max_replacement_pct"]


def test_compare_shows_effect_of_lower_relative_density():
    scenarios = pd.DataFrame({"mix_id": ["s0", "s25", "s50"], "slag_pct": [0, 25, 50]})
    table, results = compare(base(), scenarios)
    assert list(table["cement_kg"]) == pytest.approx([400, 300, 200])
    # Plain cement: 400 / 3150 = 0.126984 m3; fine = (1 - 0.738924) x 2640 = 689.24 kg.
    assert table["fine_agg_kg"].iloc[0] == pytest.approx(689.24, abs=0.01)
    # Each 100 kg of slag for cement adds 100/2900 - 100/3150 = 0.002737 m3 of paste, removing 7.22 kg of sand.
    assert table["paste_change"].iloc[1] == pytest.approx(2.737, abs=1e-3)
    assert table["fine_agg_change"].iloc[2] == pytest.approx(-14.45, abs=0.01)
    assert table["density_change"].is_monotonic_decreasing
    assert all(sum(r["volume"].values()) == pytest.approx(1.0) for r in results)
    frame, skipped = selector_frame(results)
    assert list(frame.columns) == SELECTOR_COLUMNS and skipped == []
    assert frame["slag"].tolist() == [0.0, 100.0, 200.0]


def test_selector_file_leaves_out_silica_fume():
    _, results = compare(base(), pd.DataFrame({"slag_pct": [0, 30], "silica_fume_pct": [0, 5]}))
    frame, skipped = selector_frame(results)
    assert len(frame) == 1 and skipped == ["scenario_2"]


def test_csv_and_yaml_designs_agree():
    from_yaml = proportion(load_design(EXAMPLE))
    from_csv = proportion(load_design(ROOT / "examples" / "designs.csv", row=0))
    assert from_csv["mass"] == pytest.approx(from_yaml["mass"])
    second = proportion(load_design(ROOT / "examples" / "designs.csv", row=1))
    assert second["sg"]["fly_ash"] == 2.35 and second["mass"]["coarse"] == 1040
    with pytest.raises(ValueError, match="does not exist"):
        load_design(ROOT / "examples" / "designs.csv", row=9)


def test_cli_end_to_end(tmp_path, capsys):
    main(["design", EXAMPLE, "--out", str(tmp_path / "d.csv")])
    assert "2292 kg/m3" in capsys.readouterr().out
    assert pd.read_csv(tmp_path / "d.csv")["volume_m3"].iloc[-1] == pytest.approx(1.0)
    main(["batch", EXAMPLE, "--litres", "30", "--mc-coarse", "0.5", "--mc-fine", "5.0"])
    assert "= 4.250 kg" in capsys.readouterr().out
    main(["limits", EXAMPLE])
    assert "all within the configured limits" in capsys.readouterr().out
    sel = tmp_path / "sel.csv"
    main(["compare", EXAMPLE, "--scenarios", str(ROOT / "examples" / "scenarios.csv"), "--selector-csv", str(sel)])
    assert "slag_30_silica_fume_5" in capsys.readouterr().out
    assert list(pd.read_csv(sel).columns) == SELECTOR_COLUMNS and len(pd.read_csv(sel)) == 4
    bad = tmp_path / "bad.yaml"
    bad.write_text("water: 160\nw_cm: 0.4\nair_pct: 6\ncoarse_aggregate_ssd: 2700\nabs_coarse_pct: 1\nabs_fine_pct: 1\n")
    with pytest.raises(SystemExit, match="No volume is left"):
        main(["design", str(bad)])


def test_runs_as_a_module():
    done = subprocess.run([sys.executable, "-m", "mixprop.cli", "design", EXAMPLE],
                          cwd=ROOT, capture_output=True, text=True)
    assert done.returncode == 0 and "Fine aggregate (SSD)      682.0" in done.stdout
