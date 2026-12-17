# Organic carbon fertilization #

This section describes **organic carbon and nitrogen fertilization with
farmyard manure** in eCLM.

In standard CLM5, `manunitro` in the parameter file is applied only as
mineral nitrogen. With `use_cfert = .true.`, manure is split into an
ammonium fraction and an organic fraction; the organic fraction enters
the litter pools together with manure carbon at a fixed C:N ratio.

## General Description

Each manure application adds nitrogen and carbon as shown below:

```{figure} ../images/organic_carbon_fertilization_pathways.png
:width: 650px
:name: fig_manure

Manure nitrogen and carbon pathways through the soil and litter pools.
```

The ammonium N enters the mineral N pool on the standard fertiliser
schedule, metered over 20 days from leaf-emergence onset when
`use_fertilizer = .true.`. The organic N and manure C are applied together
in a single timestep at the chosen application time. Manure C is split
between metabolic (LITR1), cellulose (LITR2) and lignin (LITR3) litter
with `manure_fmet`, `manure_fcel` and `manure_flig`. With
`manure_injection_depth > 0` it is distributed down to that soil depth;
otherwise it enters the surface litter layer.

The manure N rate is `manunitro` in the parameter file (kg N m⁻² per
application, per PFT). Only the organic share of the manure carries
carbon, so the C input is `manunitro × 1000 × (1 − manure_nh4_frac) ×
manure_CN_ratio`.

`use_cfert` requires prognostic crops (`use_crop = .true.`) and the CN
biogeochemistry model (`use_cn = .true.`).

## Inputs

### Namelist (`lnd_in`)

In `&clm_inparm`:

| Parameter        | Type    | Default   | Description                                                                                                                     |
|------------------|---------|-----------|---------------------------------------------------------------------------------------------------------------------------------|
| `use_cfert`      | logical | `.false.` | Enables organic carbon and nitrogen fertilization. Requires `use_crop = .true.` and `use_cn = .true.`.                         |
| `use_fertilizer` | logical | `.false.` | Must be `.true.` for the standard 20-day mineral fertiliser schedule (including the ammonium fraction of manure) to be applied. |
| `use_crop`       | logical | `.false.` | Prognostic crop model must be active.                                                                                           |

In the optional `&cfert_inparm` group (all entries have defaults if the
group is absent):

| Parameter | Type | Default | Description |
|---|---|---|---|
| `manure_CN_ratio` | real | `25.0` | C:N ratio of manure; sets the carbon accompanying the organic N. |
| `manure_nh4_frac` | real | `0.25` | Ammoniacal share of manure N. Must be in [0, 1]. The remainder is organic N. Typical values: ~0.25 solid farmyard manure, ~0.5–0.6 slurry. |
| `manure_fmet` | real | `0.60` | Share of manure C to metabolic litter (LITR1). |
| `manure_fcel` | real | `0.30` | Share of manure C to cellulose litter (LITR2). |
| `manure_flig` | real | `0.10` | Share of manure C to lignin litter (LITR3). `fmet + fcel + flig` must equal 1.0. |
| `manure_injection_depth` | real | `0.0` | Incorporation depth in metres. `0` = surface application only. Positive values distribute manure over soil layers within this depth. |
| `manure_apply_month` | integer | `0` | `0`: apply organic C and N at the crop's leaf-emergence onset. `1`–`12`: apply on this calendar month instead. |
| `manure_apply_day` | integer | `1` | Day of the month for calendar-date application (`manure_apply_month > 0`). |
| `manure_freq_years` | integer | `1` | Years between applications. Applications occur in calendar years where `YEAR mod manure_freq_years = 1` (or every year when ≤ 1). |

The model checks `0 ≤ manure_nh4_frac ≤ 1` and
`abs(manure_fmet + manure_fcel + manure_flig − 1) ≤ 1e-6` at startup and
aborts if either is violated.

Example `lnd_in` with namelist parameters relevant for organic C
fertilization:

   ```fortran
   &clm_inparm
    paramfile      = '<paramfile>.nc'
    use_crop       = .true.
    use_cn         = .true.
    use_fertilizer = .true.
    use_cfert      = .true.
    hist_fincl1    = 'Corg_FERT','Norg_FERT','TOTSOMC','SMINN','GRAINC'
   /
   &cfert_inparm
    manure_CN_ratio        = 25.0
    manure_nh4_frac        = 0.25
    manure_fmet            = 0.60
    manure_fcel            = 0.30
    manure_flig            = 0.10
    manure_injection_depth = 0.0
    manure_apply_month     = 0
    manure_apply_day       = 1
    manure_freq_years      = 1
   /
   ```

## New output fields for organic C fertilization

| Field                           | Available with                               | Content                                                                    |
|---------------------------------|----------------------------------------------|----------------------------------------------------------------------------|
| `Corg_FERT`                     | `use_crop = .true.` and `use_cfert = .true.` | Manure carbon input (gC m⁻² s⁻¹); nonzero in the application timestep.     |
| `Norg_FERT`                     | `use_crop = .true.` and `use_cfert = .true.` | Organic nitrogen applied with manure (gN m⁻² s⁻¹).                         |
