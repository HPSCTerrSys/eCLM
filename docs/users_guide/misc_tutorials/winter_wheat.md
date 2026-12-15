# Winter wheat #

This section describes **winter wheat in eCLM**, including autumn
planting, vernalization, overwintering and frost hardiness, and the
interaction with crop rotation and grain harvest.

The representation follows the cropland development of Boas et al.
(2021). Winter wheat is PFT 21 (`winter_wheat`) and PFT 22
(`irrigated_winter_wheat`); the same routines are also applied to
winter barley, rapeseed and the cover-crop PFTs.

## General Description

Compared with standard eCLM/CLM5, this branch adds:

- **Vernalization:** a generalized routine (`vernalization_2`, after
  Streck et al. 2003 and Lu et al. 2017) calculates a vernalization
  factor from crown temperature, including snow insulation, and scales
  GDD accumulation until the crop is fully vernalized.
- **Cold tolerance:** a frost-hardiness and winter-survival routine
  (`coldtolerance`, after Bergjord et al. 2008 and Vico et al. 2014)
  evolves `lt50` and `fsurv` during phase 2 and transfers frost-damaged
  leaf carbon and nitrogen to litter.
- **Overwintering and planting:** living winter wheat, winter barley,
  rapeseed and cover crops are kept planted over the year boundary;
  non-living winter wheat is released after day 170 for autumn
  planting.  Winter wheat is planted using its parameter-file planting
  window and temperature/GDD criteria, uses `hybgdd` directly as GDD
  to maturity, and counts as autumn-sown in rotations when
  `min_NH_planting_date > 700` (see [Cover crops and crop
  rotation](cover_crops_and_crop_rotation.md)).
- **Restart:** the cold-hardening state (`lt50`, `wdd`, `fsurv`, etc.)
  and `yrop` are written to restart files.

The routines are active whenever `use_crop = .true.`; there is no
separate namelist switch for winter wheat and the
vernalization/cold-tolerance constants are fixed in the source code.

## Inputs

### Relevant fields for winter wheat on the parameter file

Relevant fields for winter wheat:

| Parameter                                                                             | Description                                                                                                                                                                                                                                                          |
|---------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `min_NH_planting_date`, `max_NH_planting_date`                                        | Northern-hemisphere planting window in MMDD format (e.g. `901` = 1 September, `1130` = 30 November). Equivalent `min_SH_planting_date` / `max_SH_planting_date` fields are used in the southern hemisphere. Dates must be > 0; otherwise the crop cannot be planted. |
| `min_planting_temp`                                                                   | Minimum temperature threshold for planting (K); compared with the 5-day running minimum temperature `a5tmin`.                                                                                                                                                        |
| `gddmin`                                                                              | Minimum climatological GDD0 (`gdd020`) required before planting is allowed.                                                                                                                                                                                          |
| `hybgdd`                                                                              | Growing degree days from planting to maturity (used directly as `gddmaturity` for winter wheat).                                                                                                                                                                     |
| `lfemerg`                                                                             | Fraction of `hybgdd` at leaf emergence (`huileaf`).                                                                                                                                                                                                                  |
| `grnfill`                                                                             | Fraction of `hybgdd` at start of grain filling (`huigrain`).                                                                                                                                                                                                         |
| `baset`                                                                               | Base temperature for GDD accumulation (°C).                                                                                                                                                                                                                          |
| `mxtmp`                                                                               | Upper temperature cap for daily GDD accumulation (°C).                                                                                                                                                                                                               |
| `mxmat`                                                                               | Maximum days from planting to maturity/harvest.                                                                                                                                                                                                                      |
| `manunitro`                                                                           | Fertilizer/manure N rate (kg N m⁻² per application); used as mineral N when `use_cfert = .false.`.                                                                                                                                                                   |
| `leafcn`, `frootcn`, `graincn`, `lflitcn`, `slatop`, allocation and litter parameters | Standard crop physiology parameters used by phenology, allocation and litterfall.                                                                                                                                                                                    |

For a rotation run that includes winter wheat, the parameter file must
be the 81-PFT file and `min_NH_planting_date` of winter wheat must be
in the autumn (e.g. `901`–`1130`, greater than `700`) so the rotation
logic treats it as autumn-sown.

### Restart files

The restart file now stores the winter-cereal cold-hardening state and
the perennial planting year (`yrop`). If an older restart file lacks
these variables, the model issues a message and initializes them with
the planting-time defaults (`lt50 = -5 °C`, `fsurv = accfsurv =
countfsurv = 1`, rates = 0, `yrop` = current year). To start from a
spun-up restart made with a different PFT setup, set `finidat` and
`use_init_interp = .true.`.

## References

Boas, T., Bogena, H., Grünwald, T., Heinesch, B., Ryu, D., Schmidt, M.,
Vereecken, H., Western, A., and Hendricks Franssen, H.-J. (2021).
Improving the representation of cropland sites in the Community Land
Model (CLM) version 5.0. *Geoscientific Model Development*, 14(1),
573–601. <https://doi.org/10.5194/gmd-14-573-2021>
