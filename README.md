# SCM Mix Proportioning Helper

A free, open-source tool that does the arithmetic of proportioning a concrete mix by the absolute-volume method (the approach of ACI 211.1) when part of the cement is replaced with supplementary cementitious materials (SCMs): slag cement, fly ash and silica fume. You supply the design choices; the tool works out the binder masses, the absolute volumes, the fine aggregate by difference, the fresh density, batch weights corrected for aggregate moisture, a check of the replacement percentages against configurable limits, and a side-by-side comparison of replacement scenarios.

> **Status: prototype, version 0.1.** This is research software. It does the arithmetic only. It does not select water content, w/cm or air content, it does not replace trial batches, the governing code, the project specification or the engineer's judgment, and it must not be used as an approved mix design. See [Limitations](#limitations).

It is a companion to the author's [Sustainable Materials Selector](https://github.com/mdshahajalal118/sustainable-materials-selector). This tool produces consistent candidate mixes; that tool ranks them.

## Example

The example inputs in `examples/` are made up for demonstration. They are not from a real project. Every number below was printed by the commands shown.

**Design** of one cubic metre:

```
python -m mixprop.cli design examples/design.yaml --out results/example_design.csv
```

```
Mix: example_25pct_slag   (quantities per m3 of concrete, aggregates saturated surface-dry)
Cementitious content: 160.0 / 0.400 = 400.0 kg/m3   (slag 25 %, fly ash 0 %, silica fume 0 % by mass)
              material mass_kg_m3 relative_density volume_m3
                Cement      300.0             3.15    0.0952
           Slag cement      100.0             2.90    0.0345
                 Water      160.0             1.00    0.1600
                   Air        0.0                -    0.0600
Coarse aggregate (SSD)     1050.4             2.68    0.3919
  Fine aggregate (SSD)      682.0             2.64    0.2583
                 Total     2292.4                -    1.0000

Paste volume (water + cementitious): 0.2897 m3 = 29.0% of the concrete
Paste and air:                       35.0%
Mortar fraction (all but coarse):    60.8%
Fresh density (unit weight):         2292 kg/m3
w/cm check: 160.0 / 400.0 = 0.400

Saved to results/example_design.csv
```

**Batch** of 30 litres, with coarse aggregate drier than SSD and fine aggregate wetter than SSD:

```
python -m mixprop.cli batch examples/design.yaml --litres 30 --mc-coarse 0.5 --mc-fine 5.0 --out results/example_batch.csv
```

```
Mix: example_25pct_slag
Batch volume: 0.03 m3 (30 litres)
Coarse aggregate: total moisture 0.50 %, absorption 1.00 %, free moisture -0.50 %
  SSD mass            1050.4 x 0.03 = 31.512 kg
  oven-dry mass       31.512 / (1 + 1.00/100) = 31.200 kg
  mass to batch       31.200 x (1 + 0.50/100) = 31.356 kg
  free water carried  31.356 - 31.512 = -0.156 kg
Fine aggregate: total moisture 5.00 %, absorption 1.50 %, free moisture +3.50 %
  SSD mass            682.0 x 0.03 = 20.460 kg
  oven-dry mass       20.460 / (1 + 1.50/100) = 20.158 kg
  mass to batch       20.158 x (1 + 5.00/100) = 21.166 kg
  free water carried  21.166 - 20.460 = +0.706 kg
Mixing water:
  design water        160.0 x 0.03 = 4.800 kg
  water to add        4.800 - (-0.156) - (+0.706) = 4.250 kg
Check: w/cm = (4.250 -0.156 +0.706) / 12.000 = 0.400

        material  ssd_kg  correction_kg  batch_kg
          Cement   9.000          0.000     9.000
     Slag cement   3.000          0.000     3.000
Coarse aggregate  31.512         -0.156    31.356
  Fine aggregate  20.460          0.706    21.166
    Water to add   4.800         -0.550     4.250
           Total  68.772          0.000    68.772

Saved to results/example_batch.csv
```

**Limits** check of the replacement percentages:

```
python -m mixprop.cli limits examples/design.yaml
```

```
Mix: example_25pct_slag   SCM replacement, percent by mass of total cementitious material
                                 check  value_pct  limit_pct status
            Fly ash or other pozzolans        0.0       25.0   PASS
                           Slag cement       25.0       50.0   PASS
                           Silica fume        0.0       10.0   PASS
Total of fly ash, slag and silica fume       25.0       50.0   PASS
      Total of fly ash and silica fume        0.0       35.0   PASS

SCM limits: all within the configured limits
The limits are starting values. Confirm them against the governing code edition and the project specification.
```

**Compare** five replacement scenarios at the same water, w/cm, air and coarse aggregate:

```
python -m mixprop.cli compare examples/design.yaml --scenarios examples/scenarios.csv --out results/example_compare.csv --selector-csv results/example_selector_mixes.csv
```

```
Held constant: water 160.0 kg/m3, w/cm 0.400, cementitious 400.0 kg/m3, air 6.0%, coarse aggregate 1050.4 kg/m3 (SSD)
               mix_id  slag_pct  fly_ash_pct  silica_fume_pct  cement_kg  fine_agg_kg  paste_litres  density_kg_m3  fine_agg_change  paste_change  density_change
         plain_cement       0.0          0.0              0.0      400.0        689.2         287.0         2299.6              0.0           0.0             0.0
              slag_25      25.0          0.0              0.0      300.0        682.0         289.7         2292.4             -7.2           2.7            -7.2
              slag_50      50.0          0.0              0.0      200.0        674.8         292.5         2285.2            -14.4           5.5           -14.4
           fly_ash_25       0.0         25.0              0.0      300.0        663.0         296.9         2273.4            -26.2           9.9           -26.2
slag_30_silica_fume_5      30.0          0.0              5.0      260.0        673.3         293.0         2283.7            -15.9           6.0           -15.9

Saved to results/example_compare.csv

Saved 4 mix(es) in Sustainable Materials Selector format to results/example_selector_mixes.csv
Left out (that format has no silica fume column): slag_30_silica_fume_5
```

The cementitious mass is the same in every row. Because the SCMs have a lower relative density than cement, the same mass fills more volume, so the paste volume rises and the fine aggregate and density fall. The outputs of these commands are kept in `results/`.

## Installation

Python 3.10 or later.

```
pip install -r requirements.txt
python -m pytest -q
```

## How it works

All quantities are per cubic metre of concrete, aggregates saturated surface-dry (SSD), water density 1000 kg/m3.

- **Binder.** `cementitious = water / (w/cm)`. Each SCM is `cementitious x replacement % / 100`; cement is the rest.
- **Coarse aggregate.** Either `bulk volume x dry-rodded density x (1 + absorption/100)`, or the SSD mass given directly.
- **Absolute volumes.** `volume = mass / (relative density x 1000)` for each solid, `water / 1000` for water, `air % / 100` for air.
- **Fine aggregate by difference.** `fine volume = 1 - sum of all other volumes`, and `fine mass = fine volume x relative density x 1000`, so the volumes total exactly 1.000 m3.
- **Ratios.** `paste volume = water + cementitious volumes`; `mortar fraction = 1 - coarse volume`; `fresh density = sum of masses`; `w/cm check = water / cementitious`.
- **Moisture correction.** For each aggregate: `oven-dry = SSD / (1 + absorption/100)`, `mass to batch = oven-dry x (1 + total moisture/100)`, `free water = mass to batch - SSD mass`. `Water to add = design water - free water of both aggregates`. Free water is negative for dry aggregate. w/cm and total batch mass are unchanged.
- **Limits.** Each replacement percentage and two sums are compared with the maxima in `config/limits.yaml`. At the limit is a pass.
- **Compare.** The design is repeated for each scenario, changing only the replacement percentages.

More detail is in [docs/METHOD.md](docs/METHOD.md).

## Inputs

A design is a YAML file (see `examples/design.yaml`) or one row of a CSV file with the same names as columns (see `examples/designs.csv`; choose the row with `--row`, first row is 0). Lines starting with `#` are ignored in CSV files.

| Key | Meaning |
|---|---|
| `mix_id` | name of the mix (optional) |
| `water` | water content, kg/m3, with aggregates at SSD |
| `w_cm` | water-to-cementitious-materials ratio by mass |
| `air_pct` | air content, percent of concrete volume |
| `coarse_bulk_volume` and `coarse_dry_rodded_density` | bulk volume of dry-rodded coarse aggregate per m3 of concrete, and its oven-dry dry-rodded bulk density in kg/m3 |
| `coarse_aggregate_ssd` | alternative to the two keys above: coarse aggregate, kg/m3 SSD |
| `slag_pct`, `fly_ash_pct`, `silica_fume_pct` | replacement, percent by mass of total cementitious material (default 0) |
| `abs_coarse_pct`, `abs_fine_pct` | aggregate absorption, percent of oven-dry mass |
| `sg_cement`, `sg_slag`, `sg_fly_ash`, `sg_silica_fume`, `sg_coarse`, `sg_fine` | relative densities (aggregates on the SSD basis); optional, see below |

You take water, w/cm, air content and the coarse aggregate quantity from the governing document or from trial batches. The tool does not supply them.

`config/defaults.yaml` holds the relative densities used when the design does not give them. **They are typical starting values only.** Replace them with values measured for the actual materials.

`config/limits.yaml` holds the maximum replacement percentages and the warning bounds for w/cm and cementitious content. **The maxima are the author's reading of the ACI 318 limits for concrete exposed to deicing chemicals (exposure class F3) and have not been checked against a specific edition.** The warning bounds are illustrative round numbers. Set every value from the code edition and project specification that govern your work.

For `batch`, give `--volume` (m3) or `--litres`, and `--mc-coarse` and `--mc-fine` (total moisture, percent of oven-dry mass). An aggregate with no moisture given is batched at SSD.

For `compare`, the scenarios file is a CSV with columns `mix_id,slag_pct,fly_ash_pct,silica_fume_pct` (see `examples/scenarios.csv`). `--selector-csv` also writes the mixes with the column names of the Sustainable Materials Selector input:

```
mix_id,cement,slag,fly_ash,water,superplasticizer,coarse_aggregate,fine_aggregate,age_days
```

In that file aggregates are SSD masses, `superplasticizer` is written as 0 for you to edit, and mixes with silica fume are left out because that format has no column for it.

## Limitations

- **No table look-ups.** The selection tables of ACI 211.1 are not included. Water content, w/cm, air content and coarse aggregate quantity are your inputs.
- **No admixture volume.** Chemical admixtures are not included in the volumes or masses. Fibres and a second coarse or fine aggregate are not handled.
- **Strength is not predicted here.** Nothing in this tool says whether a mix will reach a strength, be workable or be durable. Changing the SCM content at constant w/cm changes strength development; only trial batches show by how much.
- **SCM limits are starting values**, not a checked copy of any code edition, and they cover one exposure condition only.
- **Default relative densities are typical values**, not properties of your materials.
- **Theoretical density.** The fresh density is calculated at the design air content; a measured value (ASTM C138) will differ.
- **Moisture correction assumes full absorption.** Dry aggregate is assumed to take up its whole absorption capacity.
- **The example inputs are made up.** The tool has not been checked against mixes from a real project.

## About

Written by Mohammad Shahjalal, Ph.D. student in Industrial Engineering, Lamar University. The first version was written with AI coding assistance.

## Licence

MIT Licence (see [LICENSE](LICENSE)).

## References

- American Concrete Institute. *ACI 211.1, Standard Practice for Selecting Proportions for Normal, Heavyweight, and Mass Concrete*.
- American Concrete Institute. *ACI 318, Building Code Requirements for Structural Concrete*. Consult the edition that governs your project.
- ASTM International. *ASTM C138/C138M, Standard Test Method for Density (Unit Weight), Yield, and Air Content (Gravimetric) of Concrete*.
