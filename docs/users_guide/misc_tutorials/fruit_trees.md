# Fruit trees #

This section describes **perennial fruit tree simulations with the
CLM5-FruitTree sub-model** implemented in eCLM.

The implementation follows Dombrowski et al. (2022). It adds a
perennial, deciduous crop phenology with chilling requirements, fruit
growth and harvest, pruning, orchard rotation and woody-crop carbon and
nitrogen allocation.

## General Description

Fruit-tree phenology is controlled by the namelist switch
`use_fruittree` in the namelist group `&clm_inparm` in the namelist
file `lnd_in`. In the eCLM configuration, the fruit-tree phenology is
used for apple PFTs in slots 35 and 36, which replace the standard
`citrus` PFTs:

| PFT index | `use_fruittree = .false.` | `use_fruittree = .true.` |
|-----------|---------------------------|--------------------------|
| 35        | `citrus`                  | `apple`                  |
| 36        | `irrigated_citrus`        | `irrigated_apple`        |

The parameter file must use the names in the right-hand column when
`use_fruittree = .true.`. A mismatch stops the model at startup. With the
default `.false.`, the standard `citrus` parameter file and standard CLM5
behaviour are unchanged.

When enabled, `FruitTreePhenology` is called in addition to
`CropPhenology` for all crop PFTs flagged as perennial (`perennial = 1`)
in the parameter file. The main processes are:

- **Transplanting and establishment.** At planting, initial carbon
  (`transplant`, with a fallback of 1 gC m⁻²) is placed in leaf transfer
  pools, the same amount in fine-root transfer pools, and 10 % in dead
  stem transfer pools for woody crops.
- **Bud burst.** Chilling days are accumulated using `crequ`; after the
  chilling requirement is met, forcing (anti-chill) days trigger bud burst
  and the start of the growing season (`CPHASE = 2`).
- **Canopy and fruit growth.** Leaf, stem, root, storage and fruit
  allocation use separate phases controlled by `grnfill`, `grnrp`, `lfmat`,
  `hybgdd`, `arootf2` and `aleafstor`. For fruit trees these GDD
  parameters are offsets added to the GDD at bud burst.
- **Harvest.** Fruit (represented by the CLM crop grain pools) is harvested
  when GDD maturity (`hybgdd`) or `max_NH_harvest_date` /
  `max_SH_harvest_date` is reached, provided fruit carbon is present.
  Harvested fruit goes to the food/product pathway; remaining carbon is
  allocated to storage pools.
- **Leaf offset and dormancy.** Leaf offset begins when the 24-hour mean
  temperature falls below `crit_temp` after the summer solstice.
  Leaf and fine-root biomass is transferred to litter over the offset
  period.
- **Pruning.** During dormancy onset, a fraction `prune_fr` of dead stem
  carbon and nitrogen is removed after the first three years
  (1095 days) since transplanting. With `mulch_pruning = 1` the pruned
  material enters the litter pools; with `mulch_pruning = 0` it is
  exported as harvest.
- **Orchard rotation.** When the time since transplanting reaches `mxmat`
  days, the orchard is clear-cut at the start of the next year:
  leaves, fine roots, live/dead coarse roots, storage and transfer pools
  enter litter/harvest fluxes, and dead stem carbon and nitrogen go to the
  wood harvest product pools. The patch can then be replanted.
- **Woody allometry.** Height uses the PFT parameters `taper` and `nstem`
  and is limited to `ztopmx` for fruit trees.

## Inputs

### Namelist (`lnd_in`)

In the `&clm_inparm` group:

| Parameter          | Type    | Default   | Description                                                                                                                       |
|--------------------|---------|-----------|-----------------------------------------------------------------------------------------------------------------------------------|
| `use_fruittree`    | logical | `.false.` | Activates the fruit-tree phenology and expects `apple` / `irrigated_apple` at PFTs 35/36.                                         |
| `use_grainproduct` | logical | `.false.` | Set to `.true.` to route harvested fruit/grain carbon and nitrogen to the crop product pools instead of returning them to litter. |

`use_fruittree = .true.` requires `use_grainproduct = .true.`,
`use_crop = .true.` and `use_cn = .true.`.

Example `lnd_in`-section with namelist parameters that are relevant
for fruit-tree phenology:

   ```fortran
   &clm_inparm
    paramfile       = '<paramfile>.nc'
    use_crop        = .true.
    use_cn          = .true.
    use_fruittree   = .true.
    use_grainproduct = .true.
    hist_fincl1     = 'CPHASE','GRAINC','TLAI','GRAINC_TO_FOOD','WOOD_HARVESTC'
   /
   ```

### Parameter file

In addition to the standard CLM5 PFT parameters, the following fields
are read when `use_fruittree = .true.`:

| Parameter                                    | Description                                                                                                                                  |
|----------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------|
| `pftname`                                    | PFT 35 must be `apple`, PFT 36 must be `irrigated_apple`.                                                                                    |
| `perennial`                                  | `1` for perennial fruit trees, `0` otherwise. Required for activating the fruit-tree routines.                                               |
| `woody`                                      | Must be `1` for apple (woody allocation and allometry).                                                                                      |
| `season_decid`                               | Must be `1` for apple (deciduous chill/forcing phenology).                                                                                   |
| `mulch_pruning`                              | `1`: pruning material is mulched into litter; `0`: pruning material is exported.                                                             |
| `prune_fr`                                   | Fraction of dead stem biomass pruned each year (0–1).                                                                                        |
| `transplant`                                 | Initial carbon at transplanting (gC m⁻²); if ≤ 0, 1 gC m⁻² is used.                                                                          |
| `crequ`                                      | Chilling requirement for bud burst.                                                                                                          |
| `crit_temp`                                  | Critical 24-hour mean temperature (K) for leaf offset.                                                                                       |
| `ndays_stor`                                 | Length of the storage/onset period (days) after bud burst.                                                                                   |
| `lfmat`                                      | GDD offset from bud burst to canopy maturity.                                                                                                |
| `grnrp`                                      | GDD offset from bud burst to start of fruit cell expansion.                                                                                  |
| `grnfill`                                    | GDD offset from bud burst to start of fruit/grain filling.                                                                                   |
| `hybgdd`                                     | GDD from bud burst to fruit maturity.                                                                                                        |
| `arootf2`                                    | Root allocation coefficient in the later fruit-tree phenological phases.                                                                     |
| `aleafstor`                                  | Leaf allocation coefficient after harvest.                                                                                                   |
| `mxmat`                                      | Maximum orchard lifetime (days since transplanting) before clear-cut rotation.                                                               |
| `ztopmx`                                     | Maximum pruned tree height (m); `laimx` is the maximum LAI.                                                                                  |
| `max_NH_harvest_date`, `max_SH_harvest_date` | Latest harvest date in northern/southern hemisphere (MMDD format, e.g. `1001` = 1 October). If absent, defaults are 31 December and 30 June. |
| `taper`, `nstem`                             | Optional woody-allometry parameters. If absent, the base-model values are used (taper 200, shrubs 10; nstem 0.1 stems m⁻²).                  |
| `pftpar20`, `pftpar28`                       | Required by the parameter reader when `use_fruittree = .true.` (standard parameter files contain these fields).                              |

Planting dates and temperatures are taken from the standard crop fields
`min_NH_planting_date`, `max_NH_planting_date`, `min_SH_planting_date`,
`max_SH_planting_date`, `planting_temp`, `min_planting_temp`, `gddmin`
and `gdd820`, using the same planting conditions as other prognostic
crops.

## Relevant output fields from fruittree simulations

| Field                                          | Content                                                                                                     |
|------------------------------------------------|-------------------------------------------------------------------------------------------------------------|
| `CPHASE`                                       | Crop phase: `0` not planted, `1` planted, `2` leaf emergence, `3` grain/fruit fill, `4` harvested.          |
| `GRAINC`, `TLAI`, `TOTVEGC`                    | Fruit/grain carbon, leaf area index and total vegetation carbon.                                            |
| `GRAINC_TO_FOOD`                               | Fruit/grain carbon harvested to the food pool.                                                              |
| `WOOD_HARVESTC`, `WOOD_HARVESTN`               | Carbon and nitrogen removed by pruning export and clear-cut harvest.                                        |
| `CHILL_DAY`, `ANTI_CHILL_DAY`, `CHILL_FLAG`    | Chilling and forcing state of the bud-burst calculation.                                                    |
| `HARVEST_FLAG`, `STORAGE_FLAG`, `OFFSET2_FLAG` | Fruit harvest, post-harvest storage growth and orchard-rotation flags.                                      |
| `A_LEAF`, `A_STEM`                             | Saved allocation coefficients.                                                                              |
| `DEADSTEMC_SOY`, `DEADSTEMC_STORAGE_SOY`       | Dead stem carbon and storage at the start of the year, used as reference for pruning and clear-cut harvest. |

## References

Dombrowski, O., Brogi, C., Hendricks Franssen, H.-J., Zanotelli, D., and
Bogena, H. (2022). CLM5-FruitTree: a new sub-model for deciduous fruit
trees in the Community Land Model (CLM5). *Geoscientific Model
Development*, 15(13), 5167–5193.
<https://doi.org/10.5194/gmd-15-5167-2022>
