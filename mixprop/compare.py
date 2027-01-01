"""Compare replacement scenarios at constant water, w/cm, air and coarse aggregate."""
import pandas as pd

from .design import SCMS, proportion

# Column names of the Sustainable Materials Selector input file (kg per m3, age in days).
SELECTOR_COLUMNS = ["mix_id", "cement", "slag", "fly_ash", "water", "superplasticizer",
                    "coarse_aggregate", "fine_aggregate", "age_days"]


def compare(base, scenarios):
    """Proportion the base design once per scenario row. Returns (table, list of results).

    `scenarios` has optional columns mix_id, slag_pct, fly_ash_pct, silica_fume_pct. A missing
    percentage means zero. Changes are measured from the first scenario.
    """
    if len(scenarios) == 0:
        raise ValueError("The scenarios file has no rows.")
    results, rows = [], []
    for i, s in enumerate(scenarios.to_dict("records")):
        d = dict(base)
        for scm in SCMS:
            value = s.get(f"{scm}_pct")
            d[f"{scm}_pct"] = 0.0 if value is None or pd.isna(value) else float(value)
        d["mix_id"] = s["mix_id"] if not pd.isna(s.get("mix_id")) else f"scenario_{i + 1}"
        r = proportion(d)
        results.append(r)
        rows.append({"mix_id": r["mix_id"], **{f"{scm}_pct": d[f"{scm}_pct"] for scm in SCMS},
                     "cement_kg": r["mass"]["cement"], "fine_agg_kg": r["mass"]["fine"],
                     "paste_litres": r["paste_volume"] * 1000, "density_kg_m3": r["density"]})
    table = pd.DataFrame(rows)
    for col in ("fine_agg_kg", "paste_litres", "density_kg_m3"):
        table[col.rsplit("_kg", 1)[0].replace("_litres", "") + "_change"] = table[col] - table[col].iloc[0]
    return table, results


def selector_frame(results, age_days=28):
    """Mixes in the column layout of the Sustainable Materials Selector. Returns (frame, skipped ids).

    That tool has no silica fume column, so mixes containing silica fume are left out. This tool
    does not handle admixtures, so superplasticizer is written as 0 for the user to edit.
    """
    rows, skipped = [], []
    for r in results:
        m = r["mass"]
        if m["silica_fume"] > 0:
            skipped.append(r["mix_id"])
            continue
        rows.append({"mix_id": r["mix_id"], "cement": m["cement"], "slag": m["slag"], "fly_ash": m["fly_ash"],
                     "water": m["water"], "superplasticizer": 0, "coarse_aggregate": m["coarse"],
                     "fine_aggregate": m["fine"], "age_days": age_days})
    return pd.DataFrame(rows, columns=SELECTOR_COLUMNS).round(1), skipped
