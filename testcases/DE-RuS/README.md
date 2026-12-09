# eCLM_FYM test cases: Selhausen (DE-RuS)

Two single-point test cases for the `eCLM_FYM_fixes` branch (github.com/tboas/eCLM). One checks backward compatibility; the other exercises the new functionality.

| Case | Purpose | Switches | Parameter file | Crops |
|---|---|---|---|---|
| `DE-RuS_WWmono_legacy` | backward compatibility: new code with all developments off | `use_cfert`, `use_covercropping`, `use_fruittree` = `.false.` | stock CLM5, 79 PFTs | winter wheat monoculture from the surface file |
| `DE-RuS_rotation_cc_full` | new functionality | all three = `.true.` | 81 PFTs (cover crops at 79/80) | realistic rotation with winter cover crops, farmyard manure at the planting of each main crop |

Common settings:
- **Site:** Selhausen (50.87 N, 6.45 E).
- **Period:** 2011 to 2019. The rotation case needs a rotation file that covers every simulated year.
- **Start:** the spun-up restart `CLM51PT_DE-RuS_BGC.clm2.r.1301-01-01-00000.nc` with `use_init_interp = .true.`, so no new spin-up is needed. The first year counts as a run-in year.
- **Forcing:** hourly ERA5, read in place from `/p/data1/jibg36/keller5/DA/TSMP-PDAF/TSMP-PDAF-testcases/eclm_pdaf_derusww/forcings`.
- **Output:** monthly h0 and daily h1.

## Folder layout

```
eCLM_FYM_testcase/
  inputs/    surface, domain, restart, both parameter files, rotation files
  scripts/   stage_inputs.sh, make_derus_rotation_landuse.py, make_cc_landuse.py/.ipynb,
             setup_testcase.py/.ipynb
  cases/     one folder per case, written by setup_testcase
```

## Running the cases

```bash
scripts/stage_inputs.sh                      # copy inputs into inputs/
```
```python
%run scripts/make_derus_rotation_landuse.py  # DE-RuS rotation file with cover crops (66 slots)
%run scripts/setup_testcase.py               # writes both cases from scratch
```
```bash
cd cases/<case> && ./submit.sh
```

`setup_testcase` writes every case file itself: lnd_in, drv_in, drv_flds_in, datm_in, the stream files, mosart_in, the modelio files, eclm.job and submit.sh. Before writing anything it checks that all inputs exist and that the parameter file matches the switches.

## New namelist parameters

All new parameters default to the original CLM5 behaviour. When every switch is off, the model gives bitwise identical results to the original code.

**`&clm_inparm`**

| Parameter | Default | Description |
|---|---|---|
| `use_cfert` | `.false.` | Organic amendment: manure adds C and N to the litter pools (instead of mineral N only) |
| `use_covercropping` | `.false.` | Calendar-driven crop rotation from `transient_landuse_file`, with winter cover crops |
| `use_fruittree` | `.false.` | Perennial apple PFTs at 35/36 (the parameter file must name them `apple`; with `.false.` it must name them `citrus`) |
| `transient_landuse_file` | none | Rotation file, needed when `use_covercropping = .true.` |
| `covercrop_paramfile` | none | Parameter file with the cover-crop PFTs; normally the same 81-PFT file as `paramfile` |

**`&cfert_inparm`** (read only when `use_cfert = .true.`)

| Parameter | Default | Description |
|---|---|---|
| `manure_CN_ratio` | 25 | C:N of the manure; sets the C input that comes with the manure N |
| `manure_nh4_frac` | 0.25 | Share of manure N that is ammonium (goes to mineral N); the rest is organic |
| `manure_fmet`, `manure_fcel`, `manure_flig` | 0.6, 0.3, 0.1 | Split of manure C into metabolic, cellulose and lignin litter; must sum to 1 |
| `manure_injection_depth` | 0 | Incorporation depth in m; 0 = surface application |
| `manure_apply_month`, `manure_apply_day` | 0, 1 | Month 0 = apply at the planting of each crop; otherwise on that calendar date |
| `manure_freq_years` | 1 | Years between applications |

The manure N rate per crop is `manunitro` in the parameter file (kg N/m² per application). A PFT with `manunitro = 0` gets no manure. In the 81-PFT file used here, the cover crops are set to 0.

**Removed:** `cn_balance_tol_c`, `cn_balance_tol_n` and `debug_covercrop` no longer exist. The C and N balance tolerance is fixed at 1e-7. A `lnd_in` that still sets one of these entries stops the model at startup.

## Input files for the new functionality

| File | Needed for | Content |
|---|---|---|
| Parameter file with 81 PFTs | `use_covercropping` | Stock PFTs 0 to 78, plus `covercrop_1` and `covercrop_2` at 79/80; `manunitro` per PFT for `use_cfert`. Built with `make_covercrop_paramfile.py` |
| Rotation file | `use_covercropping` | `YEAR`; `PCT_CFT` (main crop per year); `PCT_CFT_WINTER` (cover crop sown in autumn of that year). 66 slots, slot k = PFT 14 + k (63/64 tropical soybean, 65/66 cover crops). Older 64-slot files still work, with slots 63/64 read as the cover crops. Built with `make_derus_rotation_landuse.py` (this test case), `make_cc_landuse.py` or the generic `docs/tools/make_rotation_landuse.py` |

## DE-RuS rotation file generator

`make_derus_rotation_landuse.py` writes `inputs/derus_rotation_cc_landuse.nc`, the rotation file of the rotation case. It builds the file from the crop sequence listed at the top of the script:

| Year | Main crop (harvested that year) | Cover crop (sown that autumn) |
|---|---|---|
| 2011 | sugar beet | |
| 2012 | winter wheat | |
| 2013 | winter wheat | covercrop_1 |
| 2014 | sugar beet | |
| 2015 | winter wheat | |
| 2016 | winter barley | covercrop_1 |
| 2017 | sugar beet | |
| 2018 | winter wheat | covercrop_1 |
| 2019 | potatoes | |

- **Year convention:** year N is the crop harvested in year N, so a winter cereal entered for 2012 is sown in autumn 2011. The cover crop of year N is sown in autumn N and terminated on 31 March of N+1.
- **Crop names:** looked up in `pftname` of the parameter file, so the slot layout always matches the file the case uses (66 slots with the 81-PFT file). Edit `ROTATION` to change the sequence.
- **Coordinates:** taken from the domain file in `inputs/`.
- **Coverage:** the file must cover every simulated year. `setup_testcase` stops if it does not.

`make_cc_landuse.py` is the alternative for an existing rotation file without cover crops. It adds `covercrop_1` before every spring-sown main crop.

## Rotation calendar (`use_covercropping = .true.`)

| Date | Action |
|---|---|
| 31 Mar | a standing cover crop is terminated; its residue goes to litter |
| 1 Apr | the patch switches to this year's main crop |
| 15 Aug, 1 Sep, 1 Oct, 20 Oct | after a harvest: switch to next year's crop if it differs; sow the cover crop from `PCT_CFT_WINTER` inside its own planting window |
| 15 Oct | a cover crop is cleared if an autumn-sown main crop follows |
| 1 Nov, 15 Nov | the autumn-sown main crop of next year is sown |

## History fields

| Field | Available when | Content |
|---|---|---|
| `IVT` | `use_covercropping = .true.` | PFT currently on the patch; use it to follow the rotation (`PCT_CFT` does not count cover-crop patches) |
| `Corg_FERT` | `use_cfert = .true.` | Manure C input (gC/m²/s) |

Requesting either field in `hist_fincl` without its switch stops the model at startup.
