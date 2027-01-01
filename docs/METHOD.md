# Method

All quantities are for one cubic metre of concrete. Masses are in kg, volumes in m³, and the density of water is taken as 1000 kg/m³. Aggregate masses are in the saturated surface-dry (SSD) condition unless stated, and aggregate relative densities are on the SSD basis. Absorption and moisture content are percentages of the oven-dry aggregate mass.

The method is the absolute-volume approach described in ACI 211.1: the volumes of the solid constituents, water and air must add up to the volume of the concrete. This tool does not choose any starting value. The user brings the water content, w/cm, air content and coarse aggregate quantity from the governing document or from trial batches.

## 1. Design

```
cementitious = water / (w/cm)
mass of each SCM = cementitious × replacement % / 100
cement = cementitious − slag − fly ash − silica fume
```

Coarse aggregate is entered in one of two ways:

```
oven-dry coarse = bulk volume fraction × dry-rodded bulk density
SSD coarse      = oven-dry coarse × (1 + absorption / 100)
```

or directly as the SSD mass in kg/m³ (`coarse_aggregate_ssd`).

Absolute volumes:

```
volume of a solid = mass / (relative density × 1000)
volume of water   = water / 1000
volume of air     = air % / 100
fine aggregate volume = 1 − (cement + SCMs + water + air + coarse aggregate)
fine aggregate mass   = fine aggregate volume × relative density × 1000
```

Because the fine aggregate is found by difference, the volumes always total 1.000 m³. The design is rejected if the volume left is negative, or below `min_fine_volume_m3` in `config/defaults.yaml` (a plausibility floor chosen by the author, not a code value).

Reported ratios:

```
paste volume    = water + cement + SCMs             (air reported separately)
mortar fraction = 1 − coarse aggregate volume       (paste + air + fine aggregate)
fresh density   = sum of all masses in 1 m³
w/cm check      = water / (cement + SCMs)
```

The fresh density is the theoretical value at the design air content. It can be compared with a density measured by ASTM C138 on a trial batch.

## 2. Batch and moisture correction

Each SSD mass is multiplied by the batch volume. Then, for each aggregate:

```
oven-dry mass  = SSD mass / (1 + absorption / 100)
mass to batch  = oven-dry mass × (1 + total moisture / 100)
free water     = mass to batch − SSD mass
               = oven-dry mass × (total moisture − absorption) / 100
water to add   = design water − free water (coarse) − free water (fine)
```

Free water is positive for aggregate wetter than SSD and negative for aggregate drier than SSD. The water added plus the free water equals the design water, so w/cm is unchanged, and the total batch mass is the same before and after the correction. The correction assumes dry aggregate absorbs its full absorption capacity in the mixer.

## 3. Limits

Each replacement percentage, and the two sums (fly ash + slag + silica fume; fly ash + silica fume), is compared with its maximum in `config/limits.yaml`. A value equal to the limit passes. The shipped maxima are the author's reading of the ACI 318 limits for exposure class F3 and must be confirmed. w/cm and cementitious content outside the bounds in the same file give a warning only; those bounds are illustrative round numbers.

## 4. Compare

The design of section 1 is repeated for each scenario with the same water, w/cm, air and coarse aggregate, changing only the replacement percentages. The cementitious mass is therefore the same in every scenario. SCMs have a lower relative density than portland cement, so the same mass fills more volume: paste volume goes up, the fine aggregate found by difference goes down, and density falls. Replacing a mass `m` of cement with an SCM changes the paste volume by

```
m / (1000 × relative density of SCM) − m / (1000 × relative density of cement)
```

Changes in the table are measured from the first scenario.

The optional selector file uses the column names of the Sustainable Materials Selector. Aggregates are written as SSD masses, `superplasticizer` as 0 (this tool does not handle admixtures) and `age_days` as 28 unless `--age` is given. Mixes with silica fume are left out because that format has no column for it.
