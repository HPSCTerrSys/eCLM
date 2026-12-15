# Organic carbon fertilization #

This section describes **organic carbon and nitrogen fertilization with
farmyard manure** in eCLM.

In standard CLM5, `manunitro` in the parameter file is applied only as
mineral nitrogen. With `use_cfert = .true.`, manure is split into an
ammonium fraction and an organic fraction; the organic fraction enters the
litter pools together with manure carbon at a fixed C:N ratio, as part of
the cropland representation developed in Boas et al. (2021).

## General Description

Each application adds manure nitrogen and carbon as follows:

```text
manunitro × 1000                    total manure N per application (gN m⁻²)
  ├─ × manure_nh4_frac              ammonium N → mineral N pool (SMINN)
  │                                  → plant uptake, nitrification/denitrification, N₂O
  └─ × (1 − manure_nh4_frac)        organic N → litter N pools
       └─ × manure_CN_ratio          manure C → litter C pools (LITR1/2/3)
            └─ decomposition         → soil organic matter (TOTSOMC)
```

The ammonium N is applied on the standard fertiliser schedule, metered
over 20 days from leaf-emergence onset when `use_fertilizer = .true.`.
The organic N and the manure C are emitted as a matched pair in a single
timestep at the chosen application time. The manure C is partitioned
between metabolic (LITR1), cellulose (LITR2) and lignin (LITR3) litter
with `manure_fmet`, `manure_fcel` and `manure_flig`. With
`manure_injection_depth > 0` the input is distributed over the soil
layers down to that depth; otherwise it enters the surface litter layer.

With `use_cfert = .false.` (default), the entire manure-C pathway is
inactive and `manunitro` behaves exactly as in standard CLM5 (mineral
fertiliser N). `use_cfert` requires prognostic crops (`use_crop = .true.`).

## Inputs

### Namelist (`lnd_in`)

In `&clm_inparm`:

| Parameter | Type | Default | Description |
|---|---|---|---|
| `use_cfert` | logical | `.false.` | Enables organic carbon and nitrogen fertilization. Requires `use_crop = .true.`. |
| `use_fertilizer` | logical | `.false.` | Must be `.true.` for the standard 20-day mineral fertiliser schedule (including the ammonium fraction of manure) to be applied. |
| `use_crop` | logical | `.false.` | Prognostic crop model must be active. |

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

### Parameter file

`manunitro` in the PFT parameter file is the total manure N rate per
application in **kg N m⁻² per application** (per PFT). The model converts
it to g N m⁻² by multiplying by 1000. A PFT with `manunitro = 0` receives
no manure. Set `manunitro = 0` for cover-crop PFTs (`covercrop_1`,
`covercrop_2`) if they should not be amended. The field already exists in
standard CLM5 parameter files; no new input file is required.

Notes on timing and application:

- `manure_apply_month = 0`: organic C and N are released once at
  leaf-emergence onset of an annual crop, gated by `manure_freq_years`.
  A crop that is never planted receives no manure.
- `manure_apply_month > 0`: organic C and N are released at the first
  timestep of `manure_apply_month`/`manure_apply_day`, independent of
  planting onset, for any crop patch including perennials, gated by
  `manure_freq_years`. This is also the path to use for manure on fruit
  trees under `use_fruittree = .true.`.
- The ammonium fraction is always handled with the standard fertiliser
  schedule and the same `manure_freq_years` gate.
- With `manure_injection_depth <= 0`, manure enters the surface layer
  (decomposition layer 1) only; a positive depth distributes carbon and
  organic nitrogen proportionally over layers down to that depth.

### Manure rate and C:N calibration

With the defaults (`manure_CN_ratio = 25`, `manure_nh4_frac = 0.25`):

```text
total N    = manunitro × 1000                  (gN m⁻²)
NH4-N      = total N × manure_nh4_frac
organic N  = total N × (1 − manure_nh4_frac)
manure C   = organic N × manure_CN_ratio       (gC m⁻²)
```

Example with `manunitro = 0.002 kg N m⁻²`:

- total N = 2.0 gN m⁻² = 20 kg N ha⁻¹
- ammonium N = 0.5 gN m⁻² = 5 kg N ha⁻¹
- organic N = 1.5 gN m⁻² = 15 kg N ha⁻¹
- manure C = 1.5 × 25 = **37.5 gC m⁻²**

At a fixed `manure_CN_ratio`, `manunitro` controls total N and carbon
together. To match a target carbon input without changing the nitrogen
rate, adjust `manure_CN_ratio`:

```text
manure_CN_ratio = C_org_target / (N_tot × (1 − manure_nh4_frac))
```

where `C_org_target` is the target carbon input (gC m⁻²), `N_tot` is the
desired total manure N input (gN m⁻²) and `manure_nh4_frac` is the
ammoniacal share. A PFT with `manunitro = 0` receives no manure even when
all other settings are enabled.

## Output fields

| Field | Available with | Content |
|---|---|---|
| `Corg_FERT` | `use_crop = .true.` and `use_cfert = .true.` | Manure carbon input (gC m⁻² s⁻¹); nonzero in the application timestep. |
| `Norg_FERT` | `use_crop = .true.` and `use_cfert = .true.` | Organic nitrogen applied with manure (gN m⁻² s⁻¹). |
| `TOTSOMC`, `TOTSOMC_1m` | standard | Soil organic carbon pools receiving the retained manure carbon. |
| `SMINN`, `SMIN_NH4`, `SMIN_NO3` | standard | Mineral nitrogen pools receiving the ammonium fraction. |
| `F_N2O_NIT`, `F_N2O_DENIT` | standard | N₂O fluxes from nitrification and denitrification. |
| `NFERTILIZATION` | standard | Total fertilizer N applied (`fert` flux, including the ammonium fraction). |

Requesting `Corg_FERT` or `Norg_FERT` in `hist_fincl` when
`use_cfert = .false.` stops the model at startup because the fields are
only registered when the switch is enabled.

> **Removed namelist entries:** `cn_balance_tol_c`, `cn_balance_tol_n`
> and `debug_covercrop` from earlier development versions no longer
> exist. Remove them from `lnd_in`; the carbon and nitrogen balance
> tolerance is fixed at the CLM5 default `1e-7` and manure C/N inputs are
> included in the balance checks.

## Small tutorial: enabling manure

1. Set `manunitro` for every crop PFT that should receive manure in the
   parameter file (kg N m⁻² per application), and to `0` for PFTs that
   should not. For example, with netCDF4/nco:

   ```bash
   # set winter_wheat (PFT 21) to 0.002 kg N m-2 per application
   ncap2 -O -s 'manunitro(21)=0.002' <paramfile>.in.nc <paramfile>.out.nc
   ```

2. Add to `lnd_in`:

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

3. Run the case and check that `Corg_FERT` and `Norg_FERT` show one pulse
   per application year at the expected date and magnitude. With the
   example `manunitro = 0.002`, the expected organic carbon input is
   37.5 gC m⁻² per application (and 1.5 gN m⁻² organic N).

4. `use_cfert` can be combined with `use_covercropping` and
   `use_fruittree` in the same `&clm_inparm` group. With rotations, set
   `manunitro = 0` for cover-crop PFTs if they should not receive manure;
   with fruit trees, use `manure_apply_month > 0` for organic manure
   application.

## References

Boas, T., Bogena, H., Grünwald, T., Heinesch, B., Ryu, D., Schmidt, M.,
Vereecken, H., Western, A., and Hendricks Franssen, H.-J. (2021).
Improving the representation of cropland sites in the Community Land
Model (CLM) version 5.0. *Geoscientific Model Development*, 14(1),
573–601. <https://doi.org/10.5194/gmd-14-573-2021>
