# Winter wheat #

This section describes **winter wheat in eCLM**, including autumn
planting, vernalization, overwintering and frost hardiness, and the
interaction with crop rotation and grain harvest.

The representation follows the cropland development of Boas et al.
(2021). Winter wheat is PFT 21 (`winter_wheat`) and PFT 22
(`irrigated_winter_wheat`); the same routines are also applied to winter
barley, rapeseed and the cover-crop PFTs where noted below.

## General Description

In standard CLM5 the old winter-cereal vernalization routine is used and
winter cereals have limited cold-hardiness handling. This branch adds:

- a generalized vernalization response function (`vernalization_2`,
  following Streck et al. 2003 and Lu et al. 2017) that uses crown
  temperature including snow insulation and calculates a vernalization
  factor `vf`;
- a cold-tolerance and winter-survival routine (`coldtolerance`, based on
  Bergjord et al. 2008 and Vico et al. 2014) that tracks frost hardiness
  (`lt50`), survival rate (`fsurv`), weighted degree days (`wdd`) and
  removes frost-damaged leaf carbon and nitrogen to litter;
- correct perpetual-crop handling across the calendar year boundary so
  winter cereals are not killed on 1 January and continuous winter wheat
  does not turn into a cereal/fallow rotation;
- restart support for the cold-hardening state (`lt50`, `wdd`, `rateh`,
  `rated`, `rates`, `rater`, `fsurv`, `accfsurv`, `countfsurv`, `ck`,
  `tcrown`, `yrop`).

The routines are active whenever prognostic crops are enabled
(`use_crop = .true.`); there is no separate namelist switch for winter
wheat. With `use_crop = .false.` or for non-crop PFTs they are not used.

### Vernalization

For winter wheat, winter barley, rapeseed and cover crops the
vernalization factor `vf` is calculated from accumulated vernalization
degree days (`cumvd`) using crown temperature:

- chilling/vernalization is accumulated when crown temperature is between
  −1.3 °C and 15.7 °C, with an optimum at 4.9 °C;
- `vf = cumvd^5 / (22.5^5 + cumvd^5)`, limited to [0, 1];
- the factor scales thermal-time (GDD) accumulation until the crop is
  fully vernalized.

Crown temperature is derived from 2 m air temperature and snow depth, so
snow cover protects the crown from cold temperatures. The constants are
fixed in the source code and are not namelist parameters.

### Cold tolerance and winter survival

During phase 2 (leaf emergence to start of grain fill), the cold-tolerance
routine updates the lethal temperature `lt50` from hardening, dehardening,
low-temperature stress and respiration under snow. It calculates a daily
survival rate `fsurv` and accumulates frost damage. When frost damage
occurs, leaf carbon and nitrogen are transferred to litter; once the crop
is fully vernalized, leaf biomass is reduced according to the accumulated
survival rate. The filled cold-hardening state is written to the restart
file.

### Overwintering and planting

- On 1 January, a living winter wheat, winter barley, rapeseed or cover
  crop PFT is kept marked as planted (`cropplant = .true.`) so it is not
  reset or killed by the annual crop-housekeeping. Non-living winter
  wheat is released after day 170 (late June) to allow autumn planting.
- Planting of winter wheat is triggered from `min_NH_planting_date`
  onward when the 5-day minimum temperature `a5tmin` is at or below
  `min_planting_temp` and climatological GDD0 (`gdd020`) reaches `gddmin`.
  At or after `max_NH_planting_date` it is planted if `gdd020 ≥ gddmin`.
- Winter wheat uses `hybgdd` directly as its GDD to maturity; `lfemerg`
  and `grnfill` are fractions of that value for leaf emergence and start
  of grain fill.
- In a crop rotation (`use_covercropping = .true.`), a crop is considered
  autumn-sown when `min_NH_planting_date > 700` (MMDD format, July
  onwards). Autumn-sown crops can be switched and sown in autumn of the
  preceding year; the year convention of the rotation file is that year
  `N` is the crop harvested in year `N`. See
  [Cover crops and crop rotation](cover_crops_and_crop_rotation.md).

## Inputs

### Namelist (`lnd_in`)

Relevant entries in `&clm_inparm`:

| Parameter | Type | Default | Description |
|---|---|---|---|
| `use_crop` | logical | `.false.` | Must be `.true.` for prognostic crops including winter wheat. |
| `use_cn` | logical | `.false.` | Must be `.true.` for the coupled carbon–nitrogen crop model. |
| `use_fertilizer` | logical | `.false.` | When `.true.`, mineral fertilizer (and the ammonium fraction of manure) is applied over 20 days after leaf-emergence onset. If `.false.`, mineral fertilizer including `manunitro` is not applied. |
| `use_grainproduct` | logical | `.false.` | When `.true.`, harvested grain carbon and nitrogen are routed to the crop product pools (`GRAINC_TO_FOOD` → `grainc_to_cropprodc`). When `.false.`, harvested grain returns to litter and remains in the ecosystem. The branch also fixes the MPI broadcast of this switch so all ranks use the same setting. |
| `use_cfert` | logical | `.false.` | Enables organic carbon and nitrogen fertilization with manure; with `.false.`, `manunitro` is mineral fertilizer N as in CLM5. |
| `use_covercropping` | logical | `.false.` | Enables calendar crop rotation and cover crops; determines autumn sowing of winter wheat in a rotation. |
| `suplnitro` | character | standard | Set e.g. `'NONE'` for nitrogen-limited crops; `'ALL'` disables nitrogen limitation. |

### Parameter file

The parameter file must contain the named PFTs `winter_wheat` (21) and
`irrigated_winter_wheat` (22), with `crop = 1` and `irrigated = 0/1`.
Relevant fields for winter wheat:

| Parameter | Description |
|---|---|
| `min_NH_planting_date`, `max_NH_planting_date` | Northern-hemisphere planting window in MMDD format (e.g. `901` = 1 September, `1130` = 30 November). Equivalent `min_SH_planting_date` / `max_SH_planting_date` fields are used in the southern hemisphere. Dates must be > 0; otherwise the crop cannot be planted. |
| `min_planting_temp` | Minimum temperature threshold for planting (K); compared with the 5-day running minimum temperature `a5tmin`. |
| `gddmin` | Minimum climatological GDD0 (`gdd020`) required before planting is allowed. |
| `hybgdd` | Growing degree days from planting to maturity (used directly as `gddmaturity` for winter wheat). |
| `lfemerg` | Fraction of `hybgdd` at leaf emergence (`huileaf`). |
| `grnfill` | Fraction of `hybgdd` at start of grain filling (`huigrain`). |
| `baset` | Base temperature for GDD accumulation (°C). |
| `mxtmp` | Upper temperature cap for daily GDD accumulation (°C). |
| `mxmat` | Maximum days from planting to maturity/harvest. |
| `manunitro` | Fertilizer/manure N rate (kg N m⁻² per application); used as mineral N when `use_cfert = .false.`. |
| `leafcn`, `frootcn`, `graincn`, `lflitcn`, `slatop`, allocation and litter parameters | Standard crop physiology parameters used by phenology, allocation and litterfall. |

For a rotation run that includes winter wheat, the parameter file must be
the 81-PFT file and `min_NH_planting_date` of winter wheat must be in the
autumn (e.g. `901`–`1130`, greater than `700`) so the rotation logic treats
it as autumn-sown.

### Restart files

The restart file now stores the winter-cereal cold-hardening state and the
perennial planting year (`yrop`). If an older restart file lacks these
variables, the model issues a message and initializes them with the
planting-time defaults (`lt50 = -5 °C`, `fsurv = accfsurv = countfsurv = 1`,
rates = 0, `yrop` = current year). To start from a spun-up restart made
with a different PFT setup, set `finidat` and `use_init_interp = .true.`.

## Output fields

| Field | Content |
|---|---|
| `CPHASE` | Crop phase: `0` not planted, `1` planted, `2` leaf emergence, `3` grain fill, `4` harvested. |
| `GDDPLANT` | Growing degree days accumulated since planting (scaled by `vf` for winter wheat). |
| `GDDTSOI` | GDD accumulated from the top two soil layers since planting. |
| `GDDHARV` | GDD threshold needed to harvest (`gddmaturity` for the crop). |
| `GRAINC`, `TLAI`, `TOTVEGC` | Grain carbon, leaf area index and total vegetation carbon. |
| `Corg_FERT`, `Norg_FERT` | Manure carbon and organic nitrogen input when `use_cfert = .true.`. |

The cold-hardening variables (`lt50`, `fsurv`, `wdd`, `rateh`, `rated`,
`rates`, `rater`, `accfsurv`, `countfsurv`, `ck`, `tcrown`, `vf`, `cumvd`)
are prognostic/restart variables; dedicated history fields are not
registered for them in this branch. Use `GDDPLANT`, `CPHASE`, `TLAI` and
`GRAINC` to follow crop development.

## Small tutorial: winter wheat case

1. Use a parameter file containing `winter_wheat` (PFT 21) with a valid
   autumn planting window (`min_NH_planting_date` / `max_NH_planting_date`)
   and realistic `hybgdd`, `lfemerg`, `grnfill`, `gddmin`,
   `min_planting_temp`, `baset`, `mxtmp` and `mxmat`. For a monoculture
   case, select `winter_wheat` in the surface file (or use a surface file
   with the winter-wheat CFT fraction); no rotation file is needed.

2. Configure `lnd_in`:

   ```fortran
   &clm_inparm
    paramfile       = '<paramfile>.nc'
    use_crop        = .true.
    use_cn          = .true.
    use_fertilizer  = .true.
    use_grainproduct = .true.
    suplnitro       = 'NONE'
    hist_fincl1     = 'CPHASE','GDDPLANT','GDDTSOI','GRAINC','TLAI'
   /
   ```

   To combine with cover crops and rotation, also set the entries from
   [Cover crops and crop rotation](cover_crops_and_crop_rotation.md) and
   include `winter_wheat` in the rotation file's `PCT_CFT`.

3. From a spun-up restart:

   ```fortran
   finidat         = '<restart>.nc'
   use_init_interp = .true.
   ```

4. Run the case and inspect `CPHASE` (autumn planting, overwintering,
   spring regrowth, harvest) and `GDDPLANT`/`GRAINC`. With
   `use_grainproduct = .true.`, harvested grain leaves the plant/soil
   system through the crop product pools; with `.false.` it is routed back
   to litter.

## References

Boas, T., Bogena, H., Grünwald, T., Heinesch, B., Ryu, D., Schmidt, M.,
Vereecken, H., Western, A., and Hendricks Franssen, H.-J. (2021).
Improving the representation of cropland sites in the Community Land
Model (CLM) version 5.0. *Geoscientific Model Development*, 14(1),
573–601. <https://doi.org/10.5194/gmd-14-573-2021>
