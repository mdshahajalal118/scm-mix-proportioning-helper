"""Check SCM replacement percentages against configurable maximum limits."""
from pathlib import Path

import pandas as pd
import yaml

from .design import ROOT

LIMITS_PATH = ROOT / "config" / "limits.yaml"
# name in limits.yaml -> (label, SCMs summed)
GROUPS = {
    "fly_ash": ("Fly ash or other pozzolans", ("fly_ash",)),
    "slag": ("Slag cement", ("slag",)),
    "silica_fume": ("Silica fume", ("silica_fume",)),
    "total_scm": ("Total of fly ash, slag and silica fume", ("fly_ash", "slag", "silica_fume")),
    "fly_ash_plus_silica_fume": ("Total of fly ash and silica fume", ("fly_ash", "silica_fume")),
}


def load_limits(path=None):
    return yaml.safe_load(Path(path or LIMITS_PATH).read_text(encoding="utf-8"))


def check_limits(result, limits):
    """Return (table, warnings). A value equal to its limit passes."""
    pct = result["replacement_pct"]
    rows = []
    for key, limit in limits["max_replacement_pct"].items():
        if key not in GROUPS:
            raise ValueError(f"Unknown limit '{key}' in the limits file.")
        label, members = GROUPS[key]
        value = sum(pct[m] for m in members)
        rows.append({"check": label, "value_pct": value, "limit_pct": float(limit),
                     "status": "PASS" if value <= float(limit) + 1e-9 else "FAIL"})
    warnings = []
    bounds = limits.get("warn_bounds") or {}
    for key, label, value, fmt in (("w_cm", "w/cm", result["w_cm"], ".2f"),
                                   ("cementitious_kg_m3", "cementitious content (kg/m3)", result["cementitious"], ".0f")):
        if key in bounds:
            low, high = bounds[key]
            if not low - 1e-9 <= value <= high + 1e-9:
                warnings.append(f"{label} of {value:{fmt}} is outside the configured bounds {low} to {high}")
    return pd.DataFrame(rows), warnings
