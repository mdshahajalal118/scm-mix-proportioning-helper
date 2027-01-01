"""Command-line interface.

    python -m mixprop.cli design examples/design.yaml
    python -m mixprop.cli batch examples/design.yaml --litres 30 --mc-coarse 0.5 --mc-fine 5.0
    python -m mixprop.cli limits examples/design.yaml
    python -m mixprop.cli compare examples/design.yaml --scenarios examples/scenarios.csv
"""
import argparse

import pandas as pd

from . import __version__
from .batch import batch
from .compare import compare, selector_frame
from .design import design_table, load_defaults, load_design, proportion
from .limits import LIMITS_PATH, check_limits, load_limits


def _show(table, decimals):
    return table.to_string(index=False, na_rep="-", float_format=lambda v: f"{v:.{decimals}f}")


def _design(args):
    defaults = load_defaults(args.defaults) if args.defaults else None
    return load_design(args.design, row=args.row, defaults=defaults)


def cmd_design(args):
    r = proportion(_design(args))
    table = design_table(r)
    pct = r["replacement_pct"]
    print(f"Mix: {r['mix_id']}   (quantities per m3 of concrete, aggregates saturated surface-dry)")
    print(f"Cementitious content: {r['mass']['water']:.1f} / {r['w_cm']:.3f} = {r['cementitious']:.1f} kg/m3   "
          f"(slag {pct['slag']:g} %, fly ash {pct['fly_ash']:g} %, silica fume {pct['silica_fume']:g} % by mass)")
    out = table.copy()
    out["mass_kg_m3"] = out["mass_kg_m3"].map("{:.1f}".format)
    out["relative_density"] = out["relative_density"].map(lambda v: "-" if pd.isna(v) else f"{v:.2f}")
    out["volume_m3"] = out["volume_m3"].map("{:.4f}".format)
    print(out.to_string(index=False))
    print()
    print(f"Paste volume (water + cementitious): {r['paste_volume']:.4f} m3 = {r['paste_volume']:.1%} of the concrete")
    print(f"Paste and air:                       {r['paste_with_air']:.1%}")
    print(f"Mortar fraction (all but coarse):    {r['mortar_fraction']:.1%}")
    print(f"Fresh density (unit weight):         {r['density']:.0f} kg/m3")
    print(f"w/cm check: {r['mass']['water']:.1f} / {r['cementitious']:.1f} = {r['w_cm']:.3f}")
    if args.out:
        table.to_csv(args.out, index=False, float_format="%.4f")
        print(f"\nSaved to {args.out}")


def cmd_batch(args):
    r = proportion(_design(args))
    volume = args.volume if args.volume is not None else args.litres / 1000.0
    table, lines = batch(r, volume, args.mc_coarse, args.mc_fine)
    print(f"Mix: {r['mix_id']}")
    print("\n".join(lines))
    print()
    print(_show(table, 3))
    if args.out:
        table.to_csv(args.out, index=False, float_format="%.3f")
        print(f"\nSaved to {args.out}")


def cmd_limits(args):
    r = proportion(_design(args))
    table, warnings = check_limits(r, load_limits(args.limits))
    print(f"Mix: {r['mix_id']}   SCM replacement, percent by mass of total cementitious material")
    print(_show(table, 1))
    print()
    for w in warnings:
        print(f"Warning: {w}")
    failed = int((table["status"] == "FAIL").sum())
    print("SCM limits: " + ("all within the configured limits" if not failed else f"{failed} limit(s) EXCEEDED"))
    print("The limits are starting values. Confirm them against the governing code edition and the project specification.")


def cmd_compare(args):
    base = _design(args)
    table, results = compare(base, pd.read_csv(args.scenarios, comment="#"))
    r = results[0]
    print(f"Held constant: water {r['mass']['water']:.1f} kg/m3, w/cm {r['w_cm']:.3f}, cementitious {r['cementitious']:.1f} kg/m3, "
          f"air {r['volume']['air']:.1%}, coarse aggregate {r['mass']['coarse']:.1f} kg/m3 (SSD)")
    print(_show(table, 1))
    if args.out:
        table.to_csv(args.out, index=False, float_format="%.2f")
        print(f"\nSaved to {args.out}")
    if args.selector_csv:
        frame, skipped = selector_frame(results, args.age)
        frame.to_csv(args.selector_csv, index=False)
        print(f"\nSaved {len(frame)} mix(es) in Sustainable Materials Selector format to {args.selector_csv}")
        if skipped:
            print(f"Left out (that format has no silica fume column): {', '.join(skipped)}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="mixprop", description="Absolute-volume concrete mix arithmetic with slag, fly ash and silica fume.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True)

    def add(name, func, text):
        s = sub.add_parser(name, help=text)
        s.add_argument("design", help="design file: YAML, or CSV with one design per row")
        s.add_argument("--row", type=int, default=0, help="row of a CSV design file to use (first row is 0)")
        s.add_argument("--defaults", help="defaults file to use instead of config/defaults.yaml")
        s.set_defaults(func=func)
        return s

    d = add("design", cmd_design, "proportion one cubic metre by absolute volume")
    d.add_argument("--out", help="save the table to this CSV file")

    b = add("batch", cmd_batch, "scale to a batch and correct for aggregate moisture")
    size = b.add_mutually_exclusive_group(required=True)
    size.add_argument("--volume", type=float, help="batch volume, m3")
    size.add_argument("--litres", type=float, help="batch volume, litres")
    b.add_argument("--mc-coarse", type=float, help="total moisture of the coarse aggregate, %% of oven-dry mass (default: SSD)")
    b.add_argument("--mc-fine", type=float, help="total moisture of the fine aggregate, %% of oven-dry mass (default: SSD)")
    b.add_argument("--out", help="save the batch table to this CSV file")

    m = add("limits", cmd_limits, "check SCM replacement against the limits in config/limits.yaml")
    m.add_argument("--limits", default=str(LIMITS_PATH))

    c = add("compare", cmd_compare, "compare replacement scenarios at constant water and w/cm")
    c.add_argument("--scenarios", required=True, help="CSV with columns mix_id, slag_pct, fly_ash_pct, silica_fume_pct")
    c.add_argument("--out", help="save the comparison table to this CSV file")
    c.add_argument("--selector-csv", help="also save the mixes in Sustainable Materials Selector input format")
    c.add_argument("--age", type=int, default=28, help="age_days written to the selector file")

    args = p.parse_args(argv)
    try:
        args.func(args)
    except (ValueError, OSError) as err:
        raise SystemExit(f"Error: {err}") from None


if __name__ == "__main__":
    main()
