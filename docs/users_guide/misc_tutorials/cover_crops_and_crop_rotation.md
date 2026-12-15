# Cover crops and crop rotation #

This section describes **calendar-driven crop rotation and winter
cover crops** in eCLM.

The implementation extends the cropland representation described in
Boas et al. (2021). The crop sequence is read from an external
transient land-use file; cover crops are additional PFTs `covercrop_1`
and `covercrop_2`. The feature works for single-point and
regional/global domains.

## General Description

With `use_covercropping = .true.` eCLM:

1. reads the main crop of every simulated year from `PCT_CFT` and an
   optional winter cover crop from `PCT_CFT_WINTER` in
   `transient_landuse_file`;
2. switches the active crop PFT (`patch%itype`) on fixed calendar dates;
3. grows winter cover crops from the extra PFTs `covercrop_1` (PFT 79)
   and `covercrop_2` (PFT 80); and
4. terminates cover crops and transfers their residue to litter using the
   cover-crop PFT litter fractions.

With the default `use_covercropping = .false.` none of the rotation files
are read, the code paths are skipped, the stock 79-PFT parameter file is
accepted, and the model keeps the standard CLM5/eCLM behaviour.

When a patch switches crop, the model resets the crop phenology state
(`croplive`, `cropplant`, `idop`, `gddplant`, `harvdate`, `cphase`,
`peaklai`) for the new crop while conserving carbon and nitrogen; any
remaining excess-maintenance-respiration pool (`xsmrpool`) is released as
a flux rather than discarded. Cover-crop grain is always routed to litter,
not to the crop product pool, even when `use_grainproduct = .true.`.

## Inputs

### Namelist (`lnd_in`)

In the `&clm_inparm` group:

| Parameter                | Type      | Default   | Description                                                                                                                                                             |
|--------------------------|-----------|-----------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `use_covercropping`      | logical   | `.false.` | Enables calendar-driven crop rotation and cover crops.                                                                                                                  |
| `transient_landuse_file` | character | `' '`     | Rotation file. **Required** when `use_covercropping = .true.`.                                                                                                          |
| `covercrop_paramfile`    | character | `' '`     | Parameter file containing the `covercrop` variable (and cover-crop PFTs). **Required** when `use_covercropping = .true.`; normally the same 81-PFT file as `paramfile`. |

`use_crop = .true.` and `use_cn = .true.` are required as for
prognostic crops.

Example `lnd_in` section with parameters related to cover crops and
crop rotation:

   ```fortran
   &clm_inparm
    paramfile              = '<params81>.nc'
    covercrop_paramfile    = '<params81>.nc'
    transient_landuse_file = 'rotation.nc'
    use_crop               = .true.
    use_cn                 = .true.
    use_covercropping      = .true.
    ! use_grainproduct     = .true.   ! for cash-crop grain removal
    hist_fincl1            = 'IVT','CPHASE','TLAI','GRAINC','TOTVEGC'
   /
   ```


### Parameter file

`use_covercropping = .true.` requires an **81-PFT parameter file**
(`pft` dimension = 81, indices 0–80):

| PFT indices | Content            |
|-------------|--------------------|
| 0–78        | Standard CLM5 PFTs |
| 79          | `covercrop_1`      |
| 80          | `covercrop_2`      |

The same file should be supplied as both `paramfile` and
`covercrop_paramfile`.

`paramfile` must contain 81 PFTs.

The surface file layout is unchanged: the surface still has the
standard 64 CFT slots, and the extra cover-crop PFTs have no surface
area of their own; they are reached only by switching patch PFTs.

The `covercrop_paramfile` must contain a `covercrop` variable on the
`pft` dimension (read at startup). The rotation logic identifies the
cover-crop PFTs by the names `covercrop_1` and `covercrop_2`.

Additional parameter requirements for cover crops:

- `min_NH_planting_date` and `max_NH_planting_date` (MMDD format, e.g.
  `801` = 1 August, `1130` = 30 November) define the planting window in
  which a cover crop may be sown. The model tries sowing on 15 August,
  1 September, 1 October and 20 October and only succeeds if the date is
  inside that window.
- `manunitro` should be set to `0` for cover-crop PFTs if they should not
  receive manure when `use_cfert = .true.`.
- Standard PFT physiology and crop flags (`crop = 1`, `irrigated`,
  phenology, allocation and litter fractions) are required as for any
  crop PFT.

### Rotation file (`transient_landuse_file`)

The rotation file is a NetCDF file with dimensions `time`, `cft` and
`lndgrid`:

| Variable | Dimensions | Description |
|---|---|---|
| `YEAR(time)` | `time` | Integer calendar year of each time slice. |
| `PCT_CFT(time, cft, lndgrid)` | `time, cft, lndgrid` | Fraction of the main crop in each year (values typically 0–100 %; the model selects the slot with the largest nonzero value). |
| `PCT_CFT_WINTER(time, cft, lndgrid)` | `time, cft, lndgrid` | Optional winter cover crop sown in autumn of that year (0–100 %). If the variable is absent, no winter cover crop is sown. |
| `LONGXY(lndgrid)`, `LATIXY(lndgrid)` | `lndgrid` | Optional longitude/latitude coordinates, as in standard land-use files. |

**Year convention:** year `N` is the crop **harvested in year N**. A
winter crop entered for 2012 is therefore sown in autumn 2011. The winter
entry of year `N` is the cover crop sown in autumn `N` and terminated on
31 March `N+1`. Thus:

```text
year   main crop (PCT_CFT)     cover crop (PCT_CFT_WINTER)
2011   sugarbeet               -
2012   winter_wheat            -
2013   winter_wheat            covercrop_1
2014   sugarbeet               -
```

For each grid cell and year the model uses the single dominant crop
(largest nonzero `PCT_CFT` or `PCT_CFT_WINTER` value). The file should
cover every simulated year; before the first or after the last file year
the first/last crop is repeated. The first simulated year starts from the
crop distribution on the surface/restart file; treat the first year as a
run-in year when checking rotation results.

**`cft` slot layout** (accepted sizes 66 or 64):

- **66 slots** (recommended with the 81-PFT file): slot `k` corresponds to
  PFT index `14 + k`. Slots 1–64 are PFTs 15–78 (`temperate_corn` through
  `tropical_soybean`), slot 63/64 are tropical soybean, and slots 65/66
  are `covercrop_1` / `covercrop_2` (PFTs 79/80).
- **64 slots** (older files): slots 1–62 are PFTs 15–76; slots 63/64 are
  read as `covercrop_1` / `covercrop_2` instead of tropical soybean, so
  tropical soybean cannot be used as a rotation crop with a 64-slot file.

Other `cft` dimension sizes stop the model at startup with an error.

## Rotation calendar

On the dates below, the model acts only on the first timestep of the day:

| Date | Action |
|---|---|
| 31 March | **Terminate a standing cover crop.** If the standing crop is not this year's main crop (from `PCT_CFT`), the crop is forced through harvest by zeroing `gddmaturity` / `huigrain`; residue uses the cover crop's litter fractions. A cover crop that never emerged returns its seed carbon and nitrogen to the seed deficit. |
| 1 April | **Switch to this year's main crop.** The patch changes to the dominant crop in `PCT_CFT` for the current year. `CropPhenology` then plants it inside its own planting window. |
| 15 August, 1 September, 1 October, 20 October | **Post-harvest switch and cover-crop sowing.** On a bare patch after a main crop (not a cover crop), first switch to next year's crop if it differs from the current PFT. If the patch is still bare, try to sow the cover crop from `PCT_CFT_WINTER` of the current year, provided it is `covercrop_1`/`covercrop_2` and its planting window includes the date. On October dates, sowing is skipped if next year's main crop is autumn-sown. |
| 15 October | **Clear a cover crop before an autumn-sown main crop.** If next year's main crop is autumn-sown (its `min_NH_planting_date > 0700`, i.e. July onwards), a standing cover crop is terminated by zeroing `gddmaturity` / `huigrain`. Before a spring-sown main crop the cover crop stands until 31 March. |
| 1 November, 15 November | **Switch to next year's autumn-sown main crop.** On a bare patch, switch to next year's crop if it is autumn-sown (`min_NH_planting_date > 0700`) and differs from the current PFT. |

A crop is treated as autumn-sown when its `min_NH_planting_date` in the
parameter file is greater than `700` (July onwards, MMDD format).

## Output fields

| Field | Available with | Content |
|---|---|---|
| `IVT` | `use_covercropping = .true.` | Current patch PFT index (`patch%itype`); use it to follow the rotation and cover-crop periods. |
| `CPHASE` | standard crop output | Crop phase: `0` not planted, `1` planted, `2` leaf emergence, `3` grain fill, `4` harvested. |
| `TLAI`, `GRAINC`, `TOTVEGC` | standard crop output | Leaf area index, grain carbon and total vegetation carbon. |
| `Corg_FERT`, `Norg_FERT` | `use_cfert = .true.` | Manure carbon and organic nitrogen input if organic fertilization is enabled. |

`PCT_CFT` in history output does not count patches currently carrying a
cover-crop PFT (79/80), because these extra PFTs have no CFT surface slot.
Use `IVT` to follow the active vegetation type. Requesting `IVT` in
`hist_fincl` when `use_covercropping = .false.` stops the model at startup
because the field is not registered in that configuration.

## Small tutorial: setting up a rotation

1. **Prepare the 81-PFT parameter file.** Add `covercrop_1` and
   `covercrop_2` to PFT slots 79 and 80 of a 79-PFT file, add the
   `covercrop` variable on the `pft` dimension, and set
   `min_NH_planting_date` / `max_NH_planting_date` for the cover-crop PFTs
   (e.g. `801` / `1130`). Set `manunitro = 0` for cover crops if they
   should not receive manure.

2. **Create the rotation file.** One time slice per simulated year, main
   crop in `PCT_CFT`, optional cover crop in `PCT_CFT_WINTER`. For a 1×1
   point case with the example above:

   ```python
   import numpy as np
   from netCDF4 import Dataset

   years = [2011, 2012, 2013, 2014]
   pftnames = [...]  # read from paramfile pftname
   cft_lb = 15
   n_cft = len(pftnames) - cft_lb     # 66 for the 81-PFT file

   main = np.zeros((len(years), n_cft, 1))
   winter = np.zeros_like(main)
   main[0, pftnames.index('sugarbeet') - cft_lb] = 100.0
   main[1, pftnames.index('winter_wheat') - cft_lb] = 100.0
   main[2, pftnames.index('winter_wheat') - cft_lb] = 100.0
   winter[2, pftnames.index('covercrop_1') - cft_lb] = 100.0
   main[3, pftnames.index('sugarbeet') - cft_lb] = 100.0

   with Dataset('rotation.nc', 'w', format='NETCDF4_CLASSIC') as ds:
       ds.createDimension('time', len(years))
       ds.createDimension('cft', n_cft)
       ds.createDimension('lndgrid', 1)
       ds.createVariable('YEAR', 'i4', ('time',))[:] = years
       ds.createVariable('PCT_CFT', 'f8', ('time', 'cft', 'lndgrid'))[:] = main
       ds.createVariable('PCT_CFT_WINTER', 'f8', ('time', 'cft', 'lndgrid'))[:] = winter
   ```

3. **Configure `lnd_in`:**

   ```fortran
   &clm_inparm
    paramfile              = '<params81>.nc'
    covercrop_paramfile    = '<params81>.nc'
    transient_landuse_file = 'rotation.nc'
    use_crop               = .true.
    use_cn                 = .true.
    use_covercropping      = .true.
    ! use_grainproduct     = .true.   ! for cash-crop grain removal
    hist_fincl1            = 'IVT','CPHASE','TLAI','GRAINC','TOTVEGC'
   /
   ```

4. Run the case and inspect `IVT` to verify the crop sequence and the
   cover-crop period. Add `'Corg_FERT','Norg_FERT'` only when
   `use_cfert = .true.`.

## References

Boas, T., Bogena, H., Grünwald, T., Heinesch, B., Ryu, D., Schmidt, M.,
Vereecken, H., Western, A., and Hendricks Franssen, H.-J. (2021).
Improving the representation of cropland sites in the Community Land
Model (CLM) version 5.0. *Geoscientific Model Development*, 14(1),
573–601. <https://doi.org/10.5194/gmd-14-573-2021>
