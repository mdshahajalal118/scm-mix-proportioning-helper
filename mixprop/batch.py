"""Scale a design to a batch and correct it for aggregate moisture.

Moisture content and absorption are percentages of the oven-dry aggregate mass.
Free moisture = total moisture - absorption. Wet aggregate (positive free moisture) brings
water into the mixer, so less is added; dry aggregate (negative) takes water up, so more is added.
"""
import pandas as pd

from .design import BINDERS, LABELS, SCMS


def batch(result, volume_m3, mc_coarse_pct=None, mc_fine_pct=None):
    """Return (table, lines). `lines` spells out each step so it can be checked by hand.

    A moisture content left as None means the aggregate is batched at SSD (no correction).
    """
    if volume_m3 <= 0:
        raise ValueError("Batch volume must be greater than zero.")
    ssd = {m: kg * volume_m3 for m, kg in result["mass"].items()}
    moisture = {"coarse": mc_coarse_pct, "fine": mc_fine_pct}
    lines, rows, free_water = [f"Batch volume: {volume_m3:g} m3 ({volume_m3 * 1000:g} litres)"], [], {}
    for b in BINDERS:
        if b == "cement" or ssd[b] > 0:
            rows.append({"material": LABELS[b], "ssd_kg": ssd[b], "correction_kg": 0.0, "batch_kg": ssd[b]})
    for agg in ("coarse", "fine"):
        ab = result["absorption"][agg]
        mc = ab if moisture[agg] is None else float(moisture[agg])
        if mc < 0:
            raise ValueError("Moisture content cannot be negative.")
        oven_dry = ssd[agg] / (1 + ab / 100.0)
        moist = oven_dry * (1 + mc / 100.0)
        free_water[agg] = moist - ssd[agg]
        name = LABELS[agg].replace(" (SSD)", "")
        lines += [
            f"{name}: total moisture {mc:.2f} %, absorption {ab:.2f} %, free moisture {mc - ab:+.2f} %",
            f"  SSD mass            {result['mass'][agg]:.1f} x {volume_m3:g} = {ssd[agg]:.3f} kg",
            f"  oven-dry mass       {ssd[agg]:.3f} / (1 + {ab:.2f}/100) = {oven_dry:.3f} kg",
            f"  mass to batch       {oven_dry:.3f} x (1 + {mc:.2f}/100) = {moist:.3f} kg",
            f"  free water carried  {moist:.3f} - {ssd[agg]:.3f} = {free_water[agg]:+.3f} kg",
        ]
        rows.append({"material": name, "ssd_kg": ssd[agg], "correction_kg": free_water[agg], "batch_kg": moist})
    water = ssd["water"] - free_water["coarse"] - free_water["fine"]
    if water < 0:
        raise ValueError("The aggregates carry more free water than the design allows; mixing water would be negative.")
    lines += [
        "Mixing water:",
        f"  design water        {result['mass']['water']:.1f} x {volume_m3:g} = {ssd['water']:.3f} kg",
        f"  water to add        {ssd['water']:.3f} - ({free_water['coarse']:+.3f}) - ({free_water['fine']:+.3f}) = {water:.3f} kg",
    ]
    rows.append({"material": "Water to add", "ssd_kg": ssd["water"], "correction_kg": water - ssd["water"], "batch_kg": water})
    table = pd.DataFrame(rows)
    total = table[["ssd_kg", "correction_kg", "batch_kg"]].sum()
    table.loc[len(table)] = {"material": "Total", **total.to_dict()}
    cm = sum(ssd[b] for b in BINDERS)
    effective = water + free_water["coarse"] + free_water["fine"]
    lines.append(f"Check: w/cm = ({water:.3f} {free_water['coarse']:+.3f} {free_water['fine']:+.3f}) / {cm:.3f} = {effective / cm:.3f}")
    return table, lines
