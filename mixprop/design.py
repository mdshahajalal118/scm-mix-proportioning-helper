"""Absolute-volume proportioning of one cubic metre of concrete.

The user supplies water content, w/cm, air content and the coarse aggregate quantity.
Everything here is arithmetic on those choices; nothing is looked up from a table.
Masses are kg per m3 of concrete, aggregates in the saturated surface-dry (SSD) condition.
"""
import math
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULTS_PATH = ROOT / "config" / "defaults.yaml"
WATER_DENSITY = 1000.0   # kg/m3
SCMS = ("slag", "fly_ash", "silica_fume")
BINDERS = ("cement",) + SCMS
MATERIALS = BINDERS + ("water", "air", "coarse", "fine")
LABELS = {"cement": "Cement", "slag": "Slag cement", "fly_ash": "Fly ash", "silica_fume": "Silica fume",
          "water": "Water", "air": "Air", "coarse": "Coarse aggregate (SSD)", "fine": "Fine aggregate (SSD)"}


def load_defaults(path=None):
    return yaml.safe_load(Path(path or DEFAULTS_PATH).read_text(encoding="utf-8"))


def load_design(path, row=0, defaults=None):
    """Read a design from a YAML file or from one row of a CSV file; missing keys take the defaults."""
    path = Path(path)
    if path.suffix.lower() == ".csv":
        rows = pd.read_csv(path, comment="#")
        if not 0 <= row < len(rows):
            raise ValueError(f"{path.name} has {len(rows)} row(s); row {row} does not exist.")
        raw = rows.iloc[row].dropna().to_dict()
    else:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    design = dict(load_defaults() if defaults is None else defaults)
    design.update({k: v for k, v in raw.items() if v is not None})
    return design


def _num(d, key, default=None):
    if d.get(key) is None:
        if default is None:
            raise ValueError(f"The design needs a value for '{key}'.")
        return default
    try:
        value = float(d[key])
    except (TypeError, ValueError):
        raise ValueError(f"'{key}' must be a number, got {d[key]!r}.") from None
    if not math.isfinite(value):
        raise ValueError(f"'{key}' must be a finite number.")
    return value


def proportion(d):
    """Proportion 1 m3 of concrete. Returns a dict of masses, volumes and summary ratios."""
    water, w_cm, air_pct = _num(d, "water"), _num(d, "w_cm"), _num(d, "air_pct")
    if water <= 0 or w_cm <= 0:
        raise ValueError("Water content and w/cm must be greater than zero.")
    if not 0 <= air_pct < 100:
        raise ValueError("Air content must be between 0 and 100 percent.")
    pct = {s: _num(d, f"{s}_pct", 0.0) for s in SCMS}
    if min(pct.values()) < 0 or sum(pct.values()) > 100:
        raise ValueError("Replacement percentages must be zero or more and total no more than 100.")
    sg = {m: _num(d, f"sg_{m}") for m in BINDERS + ("coarse", "fine")}
    absorption = {a: _num(d, f"abs_{a}_pct") for a in ("coarse", "fine")}
    if min(sg.values()) <= 0 or min(absorption.values()) < 0:
        raise ValueError("Relative densities must be greater than zero and absorption zero or more.")

    # Binder: total cementitious content from water and w/cm, then split by mass.
    cementitious = water / w_cm
    mass = {s: cementitious * pct[s] / 100.0 for s in SCMS}
    mass["cement"] = cementitious - sum(mass.values())
    mass["water"], mass["air"] = water, 0.0

    # Coarse aggregate: bulk volume x dry-rodded density gives oven-dry mass, or SSD mass given directly.
    by_bulk, direct = d.get("coarse_bulk_volume") is not None, d.get("coarse_aggregate_ssd") is not None
    if by_bulk == direct:
        raise ValueError("Give the coarse aggregate either as 'coarse_bulk_volume' with "
                         "'coarse_dry_rodded_density', or as 'coarse_aggregate_ssd' (kg/m3), not both.")
    if by_bulk:
        oven_dry = _num(d, "coarse_bulk_volume") * _num(d, "coarse_dry_rodded_density")
        mass["coarse"] = oven_dry * (1 + absorption["coarse"] / 100.0)
    else:
        mass["coarse"] = _num(d, "coarse_aggregate_ssd")
    if mass["coarse"] <= 0:
        raise ValueError("The coarse aggregate quantity must be greater than zero.")

    # Absolute volumes; fine aggregate takes whatever is left of 1 m3.
    volume = {m: mass[m] / (sg[m] * WATER_DENSITY) for m in BINDERS + ("coarse",)}
    volume["water"], volume["air"] = water / WATER_DENSITY, air_pct / 100.0
    volume["fine"] = 1.0 - sum(volume.values())
    floor = _num(d, "min_fine_volume_m3", 0.0)
    if volume["fine"] < 0:
        raise ValueError(f"No volume is left for fine aggregate: the other constituents total "
                         f"{1 - volume['fine']:.4f} m3 per m3 of concrete.")
    if volume["fine"] < floor:
        raise ValueError(f"Only {volume['fine']:.4f} m3 is left for fine aggregate, below the plausibility "
                         f"floor of {floor} m3 (min_fine_volume_m3). Check the inputs.")
    mass["fine"] = volume["fine"] * sg["fine"] * WATER_DENSITY

    paste = volume["water"] + sum(volume[b] for b in BINDERS)
    return {
        "mix_id": str(d.get("mix_id", "mix")), "cementitious": cementitious, "replacement_pct": pct,
        "mass": mass, "volume": volume, "sg": sg, "absorption": absorption,
        "paste_volume": paste,                      # water + cementitious materials, m3 per m3
        "paste_with_air": paste + volume["air"],
        "mortar_fraction": 1.0 - volume["coarse"],  # everything except coarse aggregate
        "density": sum(mass.values()),              # fresh density, kg/m3, at the design air content
        "w_cm": water / sum(mass[b] for b in BINDERS),
    }


def design_table(result):
    """One row per constituent: SSD mass, relative density, absolute volume; then a total row."""
    sg = dict(result["sg"], water=1.0)
    rows = [{"material": LABELS[m], "mass_kg_m3": result["mass"][m], "relative_density": sg.get(m),
             "volume_m3": result["volume"][m]} for m in MATERIALS
            if m not in SCMS or result["mass"][m] > 0]
    rows.append({"material": "Total", "mass_kg_m3": result["density"], "relative_density": None,
                 "volume_m3": sum(result["volume"].values())})
    return pd.DataFrame(rows)
