#!/usr/bin/env python3
"""
setup_testcase.py -- Selhausen (DE-RuS) test cases for eCLM_FYM_fixes, written
from scratch (no files copied from earlier cases).

Two cases:

  legacy    winter wheat monoculture, ALL developments OFF
            use_cfert = use_covercropping = use_fruittree = .false.
            stock 79-PFT parameter file, crop from the surface file,
            no rotation file, no &cfert_inparm
            -> backward-compatibility test

  rotation  realistic crop rotation with winter cover crops, ALL ON
            use_cfert = use_covercropping = use_fruittree = .true.
            81-PFT parameter file (paramfile = covercrop_paramfile),
            66-slot rotation file from make_cc_landuse.py,
            &cfert_inparm with default values

Every case file is written by this script: lnd_in, drv_in, drv_flds_in,
datm_in, the five datm stream files, mosart_in, the nine *_modelio.nml,
eclm.job and submit.sh. Start from the spun-up DE-RuS restart (FINIDAT, via
use_init_interp), ERA5 forcing read in place from the keller5 PDAF folder.

The script assumes the inputs exist in INPUTS (surface, domain, both parameter
files, rotation file, restart) and checks every path before writing anything.

Jupyter:   %run setup_testcase.py              (both cases)
           %run setup_testcase.py legacy
           %run setup_testcase.py rotation
Submit:    cd <case> && ./submit.sh
"""
import os
import sys
import glob
from pathlib import Path

os.environ["HDF5_USE_FILE_LOCKING"] = "FALSE"
import numpy as np
import netCDF4 as nc

# =============================================================================
# settings
# =============================================================================
TESTDIR   = "/p/project1/cjicg41/jicg4180/eCLM_FYM_testcase"
INPUTS    = f"{TESTDIR}/inputs"
CASES     = f"{TESTDIR}/cases"

COMMON    = "/p/scratch/cslts/shared_data/rlmod_eCLM/common"        # snow, ndep, popdens, aerosol, topo, ...
FORC_DIR  = "/p/data1/jibg36/keller5/DA/TSMP-PDAF/TSMP-PDAF-testcases/eclm_pdaf_derusww/forcings"  # ERA5, YYYY-MM.nc
ECLM_EXE  = "/p/project1/cjicg41/jicg4180/eCLM_devel/clm5_0/install/bin/eclm.exe"
ECLM_ENV  = "/p/scratch/cslts/shared_data/TSMP2_S2025/${SYSTEMNAME^^}_eCLM_RELEASE-Intel/jsc.2025.intel.psmpi"

PARAM79   = f"{INPUTS}/clm5_params_manunitro0004_default.nc"                         # stock, 79 PFTs
PARAM81   = f"{INPUTS}/clm5_params_rotation_SBtuned_WBfromWW_CCtuned_v1_WBww_cc81.nc"  # 81 PFTs
ROTATION  = f"{INPUTS}/derus_rotation_cc_landuse.nc"                                 # make_cc_landuse.py
# spun-up restart; interpolated onto the case at startup (use_init_interp), so the
# same file serves both cases although their PFT setups differ
FINIDAT   = f"{INPUTS}/CLM51PT_DE-RuS_BGC.clm2.r.1301-01-01-00000.nc"

START_YEAR, END_YEAR = 2011, 2019          # simulated years = years of the rotation file; forcing complete 1992-01 .. 2020-07
CO2_PPMV  = 400.0                          # constant CO2, mean of the 2010s
ACCOUNT, PARTITION, WALLTIME = "jicg41", "dc-cpu", "01:00:00"
USERNAME  = "boas1"
ZBOT_FROM_FORCING = True                   # ZBOT (10 m) is in the forcing files; set False if datm
                                           # cannot read it (it has no time dimension) -> datm default
OVERWRITE = False

# default organic-amendment settings (&cfert_inparm), rotation case only
CFERT = {
    "manure_CN_ratio":        25.0,   # C:N of farmyard manure
    "manure_nh4_frac":        0.25,   # ammoniacal share of manure N
    "manure_fmet":            0.60,   # metabolic litter (LITR1)
    "manure_fcel":            0.30,   # cellulose litter (LITR2)
    "manure_flig":            0.10,   # lignin litter (LITR3); fmet + fcel + flig = 1
    "manure_injection_depth": 0.0,    # m; 0 = surface application
    "manure_apply_month":     0,      # 0 = at the planting event
    "manure_apply_day":       1,
    "manure_freq_years":      1,      # every year
}

CASE_DEFS = {
    "legacy": dict(
        name="DE-RuS_WWmono_legacy",
        paramfile=PARAM79, rotation=None,
        use_cfert=False, use_covercropping=False, use_fruittree=False,
    ),
    "rotation": dict(
        name="DE-RuS_rotation_cc_full",
        paramfile=PARAM81, rotation=ROTATION,
        use_cfert=True, use_covercropping=True, use_fruittree=True,
    ),
}

# monthly history (h0) and daily history (h1)
HIST_H0 = ["TOTSOMC", "TOTSOMC_1m", "TOTLITC", "LITR1C", "LITR2C", "LITR3C", "SOILC_HR",
           "TOTVEGC", "TOTECOSYSC", "TOTCOLC", "LEAFC", "FROOTC", "GRAINC",
           "GPP", "NEE", "NBP", "NPP", "ER", "HR",
           "SMINN", "SMIN_NH4", "SMIN_NO3", "TOTSOMN", "TOTECOSYSN",
           "F_N2O_DENIT", "F_N2O_NIT", "TLAI", "TSOI", "H2OSOI"]
HIST_H1 = ["GPP", "TLAI", "TOTVEGC", "TOTCOLC", "GRAINC", "LEAFC", "CPHASE"]
HIST_ROTATION_EXTRA = ["IVT"]               # only exists with use_covercropping = .true.
HIST_CFERT_EXTRA = ["Corg_FERT"]            # only exists with use_cfert = .true.


# =============================================================================
# helpers
# =============================================================================
def fl(x):
    return ".true." if x else ".false."


def write(path, text, mode=0o644):
    path = Path(path)
    path.write_text(text)
    path.chmod(mode)


def one_file(pattern):
    hits = sorted(glob.glob(os.path.join(INPUTS, pattern)))
    if len(hits) != 1:
        raise SystemExit(f"expected exactly one {pattern} in {INPUTS}, found {[os.path.basename(h) for h in hits]}")
    return hits[0]


def pftnames(path):
    with nc.Dataset(path) as d:
        return [r.tobytes().decode("ascii", "ignore").strip("\x00 ").strip() for r in np.asarray(d["pftname"][:])]


def nml_list(items):
    return ",".join(f"'{v}'" for v in items)


# =============================================================================
# checks (nothing is written before all of them pass)
# =============================================================================
def check_inputs(d):
    surf = one_file("surfdata*.nc")
    dom = one_file("domain*.nc")
    need = [surf, dom, d["paramfile"], ECLM_EXE, FINIDAT,
            f"{COMMON}/snicar_drdt_bst_fit_60_c070416.nc",
            f"{COMMON}/snicar_optics_5bnd_c090915.nc",
            f"{COMMON}/fndep_clm_hist_b.e21.BWHIST.f09_g17.CMIP6-historical-WACCM.ensmean_1849-2015_monthly_0.9x1.25_c180926.nc",
            f"{COMMON}/clmforc.Li_2017_HYDEv3.2_CMIP6_hdm_0.5x0.5_AVHRR_simyr1850-2016_c180202.nc",
            f"{COMMON}/CLM50_tbuildmax_Oleson_2016_0.9x1.25_simyr1849-2106_c160923.nc",
            f"{COMMON}/clmforc.Li_2012_climo1995-2011.T62.lnfm_Total_c140423.nc",
            f"{COMMON}/finundated_inversiondata_0.9x1.25_c170706.nc",
            f"{COMMON}/megan21_emis_factors_78pft_c20161108.nc",
            f"{COMMON}/aerosoldep_WACCM.ensmean_monthly_hist_1849-2015_0.9x1.25_CMIP6_c180926.nc",
            f"{COMMON}/topodata_0.9x1.25_USGS_070110_stream_c151201.nc"]
    # forcing: every month of the run plus January after the last year (stop date)
    need += [f"{FORC_DIR}/{y}-{m:02d}.nc" for y in range(START_YEAR, END_YEAR + 1) for m in range(1, 13)]
    need += [f"{FORC_DIR}/{END_YEAR + 1}-01.nc"]
    if d["rotation"]:
        need.append(d["rotation"])
    missing = [p for p in need if not os.path.exists(p)]
    if missing:
        print("MISSING inputs:")
        for p in missing:
            print("   ", p)
        if any("aerosoldep" in p or "topodata" in p for p in missing):
            print("   aerosol/topography file not in COMMON: find the path an existing case uses with\n"
                  "   grep -h -A2 '<filePath>' <old case>/datm.streams.txt.presaero.clim_2000 "
                  "<old case>/datm.streams.txt.topo.observed\n   and set COMMON_AERO/TOPO below accordingly.")
        raise SystemExit("inputs missing, nothing written")

    # parameter file must match the switches (otherwise pftconrd stops at startup)
    pn = pftnames(d["paramfile"])
    if d["use_covercropping"]:
        if len(pn) != 81 or pn[79:81] != ["covercrop_1", "covercrop_2"]:
            raise SystemExit(f"use_covercropping needs the 81-PFT file (covercrop_1/2 at 79/80): {d['paramfile']}")
    else:
        if len(pn) != 79 or pn[77] != "tropical_soybean":
            raise SystemExit(f"use_covercropping = .false. needs a stock 79-PFT file: {d['paramfile']}")
    want = "apple" if d["use_fruittree"] else "citrus"
    if not pn[35].startswith(want):
        raise SystemExit(f"use_fruittree = {fl(d['use_fruittree'])} needs '{want}' at PFT 35, file has '{pn[35]}'")

    if d["rotation"]:
        with nc.Dataset(d["rotation"]) as r:
            yrs = np.asarray(r["YEAR"][:]).astype(int)
            nslot = len(r.dimensions["cft"])
            haswin = "PCT_CFT_WINTER" in r.variables
        if nslot not in (64, 66):
            raise SystemExit(f"rotation file has {nslot} cft slots, model accepts 64 or 66")
        if not haswin:
            raise SystemExit("rotation file has no PCT_CFT_WINTER (run make_cc_landuse.py)")
        if yrs.min() > START_YEAR or yrs.max() < END_YEAR:
            raise SystemExit(f"rotation file covers {yrs.min()}-{yrs.max()}, run is {START_YEAR}-{END_YEAR}: "
                             "years outside the file repeat its first or last crop")
        print(f"   rotation file: {nslot} slots, years {yrs.min()}-{yrs.max()}")
    return surf, dom


# =============================================================================
# writers
# =============================================================================
def lnd_in(d, surf, dom):
    hist0 = HIST_H0 + (HIST_CFERT_EXTRA if d["use_cfert"] else [])
    hist1 = HIST_H1 + (HIST_ROTATION_EXTRA if d["use_covercropping"] else []) \
                    + (HIST_CFERT_EXTRA if d["use_cfert"] else [])
    ndep_y = max(1849, min(2015, START_YEAR))
    pop_y = max(1850, min(2016, START_YEAR))

    fym = ""
    if d["use_covercropping"]:
        fym += f" covercrop_paramfile = '{d['paramfile']}'\n"
        fym += f" transient_landuse_file = '{d['rotation']}'\n"
    cfert = ""
    if d["use_cfert"]:
        cfert = "&cfert_inparm\n" + "".join(f" {k} = {v}\n" for k, v in CFERT.items()) + "/\n"

    return f"""&clm_inparm
 albice = 0.50,0.30
 co2_ppmv = {CO2_PPMV}
 co2_type = 'constant'
 create_crop_landunit = .true.
 dtime = 1800
 fatmlndfrc = '{dom}'
 finidat = '{FINIDAT}'
 fsnowaging = '{COMMON}/snicar_drdt_bst_fit_60_c070416.nc'
 fsnowoptics = '{COMMON}/snicar_optics_5bnd_c090915.nc'
 fsurdat = '{surf}'
 glc_do_dynglacier = .false.
 glc_snow_persistence_max_days = 0
 h2osno_max = 10000.0
 hist_empty_htapes = .true.
 hist_fincl1 = {nml_list(hist0)}
 hist_fincl2 = {nml_list(hist1)}
 hist_mfilt = 1,365
 hist_nhtfrq = 0,-24
 int_snow_max = 2000.
 irrigate = .true.
 maxpatch_glcmec = 10
 maxpatch_pft = 79
 n_melt_glcmec = 10.0d00
 nlevsno = 5
 nsegspc = 35
 paramfile = '{d['paramfile']}'
 run_zero_weight_urban = .false.
 soil_layerstruct = '10SL_3.5m'
 spinup_state = 0
 suplnitro = 'NONE'
 use_bedrock = .true.
 use_century_decomp = .true.
 use_cfert = {fl(d['use_cfert'])}
 use_cn = .true.
 use_covercropping = {fl(d['use_covercropping'])}
 use_crop = .true.
 use_dynroot = .false.
 use_fates = .false.
 use_fertilizer = .true.
 use_flexiblecn = .true.
 use_fruittree = {fl(d['use_fruittree'])}
 use_fun = .true.
 use_grainproduct = .true.
 use_hydrstress = .true.
 use_init_interp = .true.
 use_lai_streams = .false.
 use_lch4 = .true.
 use_luna = .true.
 use_nguardrail = .true.
 use_nitrif_denitrif = .true.
 use_soil_moisture_streams = .false.
 use_vertsoilc = .true.
{fym}/
&clm_initinterp_inparm
 init_interp_method = 'general'
 init_interp_fill_missing_with_natveg = .true.
/
&ndepdyn_nml
 ndep_taxmode = 'cycle'
 ndep_varlist = 'NDEP_month'
 ndepmapalgo = 'bilinear'
 stream_fldfilename_ndep = '{COMMON}/fndep_clm_hist_b.e21.BWHIST.f09_g17.CMIP6-historical-WACCM.ensmean_1849-2015_monthly_0.9x1.25_c180926.nc'
 stream_year_first_ndep = {ndep_y}
 stream_year_last_ndep = {ndep_y}
/
&popd_streams
 popdensmapalgo = 'bilinear'
 stream_fldfilename_popdens = '{COMMON}/clmforc.Li_2017_HYDEv3.2_CMIP6_hdm_0.5x0.5_AVHRR_simyr1850-2016_c180202.nc'
 stream_year_first_popdens = {pop_y}
 stream_year_last_popdens = {pop_y}
/
&urbantv_streams
 stream_fldfilename_urbantv = '{COMMON}/CLM50_tbuildmax_Oleson_2016_0.9x1.25_simyr1849-2106_c160923.nc'
 stream_year_first_urbantv = {START_YEAR}
 stream_year_last_urbantv = {START_YEAR}
 urbantvmapalgo = 'nn'
/
&light_streams
 lightngmapalgo = 'bilinear'
 stream_fldfilename_lightng = '{COMMON}/clmforc.Li_2012_climo1995-2011.T62.lnfm_Total_c140423.nc'
 stream_year_first_lightng = 0001
 stream_year_last_lightng = 0001
/
&soil_moisture_streams
/
&lai_streams
/
&atm2lnd_inparm
 glcmec_downscale_longwave = .true.
 lapse_rate = 0.006
 lapse_rate_longwave = 0.032
 longwave_downscaling_limit = 0.5
 precip_repartition_glc_all_rain_t = 0.
 precip_repartition_glc_all_snow_t = -2.
 precip_repartition_nonglc_all_rain_t = 2.
 precip_repartition_nonglc_all_snow_t = 0.
 repartition_rain_snow = .true.
/
&lnd2atm_inparm
 melt_non_icesheet_ice_runoff = .true.
/
&clm_canopyhydrology_inparm
 interception_fraction = 1.0
 maximum_leaf_wetted_fraction = 0.05
 snowveg_flag = 'ON_RAD'
 use_clm5_fpi = .true.
/
&cnphenology
 initial_seed_at_planting = 3.d00
/
&clm_soilhydrology_inparm
/
&dynamic_subgrid
/
&cnvegcarbonstate
 initial_vegc = 100.d00
/
&finidat_consistency_checks
/
&dynpft_consistency_checks
/
&century_soilbgcdecompcascade
 initial_cstocks = 200.0d00, 200.0d00, 200.0d00
 initial_cstocks_depth = 1.50d00
/
&soilhydrology_inparm
 baseflow_scalar = 0.001d00
/
&luna
 jmaxb1 = 0.093563
/
&friction_velocity
 zetamaxstable = 0.5d00
/
&mineral_nitrogen_dynamics
/
&soilwater_movement_inparm
 dtmin = 60.
 expensive = 42
 flux_calculation = 1
 inexpensive = 1
 lower_boundary_condition = 2
 soilwater_movement_method = 1
 upper_boundary_condition = 1
 verysmall = 1.e-8
 xtolerlower = 1.e-2
 xtolerupper = 1.e-1
/
&rooting_profile_inparm
 rooting_profile_method_carbon = 1
 rooting_profile_method_water = 1
/
&soil_resis_inparm
 soil_resis_method = 1
/
&bgc_shared
 constrain_stress_deciduous_onset = .true.
 decomp_depth_efolding = 10.0
/
&canopyfluxes_inparm
 use_undercanopy_stability = .false.
/
&aerosol
 fresh_snw_rds_max = 204.526d00
/
&clmu_inparm
 building_temp_method = 1
 urban_hac = 'ON_WASTEHEAT'
 urban_traffic = .false.
/
&clm_soilstate_inparm
 organic_frac_squared = .false.
/
&clm_nitrogen
 carbon_resp_opt = 0
 cn_evergreen_phenology_opt = 1
 cn_partition_opt = 1
 cn_residual_opt = 1
 cnratio_floating = .true.
 downreg_opt = .false.
 lnc_opt = .true.
 mm_nuptake_opt = .true.
 nscalar_opt = .true.
 plant_ndemand_opt = 3
 reduce_dayl_factor = .false.
 substrate_term_opt = .true.
 temp_scalar_opt = .true.
 vcmax_opt = 3
/
&clm_snowhydrology_inparm
 lotmp_snowdensity_method = 'Slater2017'
 reset_snow = .false.
 reset_snow_glc = .false.
 reset_snow_glc_ela = 1.e9
 snow_overburden_compaction_method = 'Vionnet2012'
 upplim_destruct_metamorph = 175.d00
 wind_dependent_snow_density = .true.
/
&cnprecision_inparm
 cnegcrit = -1.d+3
 ncrit = 1.d-9
 nnegcrit = -6.d+0
/
&clm_glacier_behavior
 glacier_region_behavior = 'single_at_atm_topo','virtual','virtual','multiple'
 glacier_region_ice_runoff_behavior = 'melted','melted','remains_ice','remains_ice'
 glacier_region_melt_behavior = 'remains_in_place','replaced_by_ice','replaced_by_ice','replaced_by_ice'
 glacier_region_rain_to_snow_behavior = 'converted_to_snow','converted_to_snow','converted_to_snow','converted_to_snow'
/
&crop
 baset_latvary_intercept = 12.0d00
 baset_latvary_slope = 0.4d00
 baset_mapping = 'varytropicsbylat'
/
&irrigation_inparm
 irrig_depth = 0.6
 irrig_length = 14400
 irrig_min_lai = 0.0
 irrig_start_time = 21600
 irrig_target_smp = -3400.
 irrig_threshold_fraction = 1.0
 limit_irrigation_if_rof_enabled = .false.
/
&ch4par_in
 finundation_method = 'TWS_inversion'
 use_aereoxid_prog = .true.
/
&clm_humanindex_inparm
 calc_human_stress_indices = 'FAST'
/
&cnmresp_inparm
 br_root = 0.83d-06
/
&photosyns_inparm
 leafresp_method = 2
 light_inhibit = .true.
 modifyphoto_and_lmr_forcrop = .true.
 rootstem_acc = .false.
 stomatalcond_method = 'Medlyn2011'
/
&cnfire_inparm
 fire_method = 'li2016crufrc'
/
&cn_general
 dribble_crophrv_xsmrpool_2atm = .false.
/
&nitrif_inparm
/
&lifire_inparm
 boreal_peatfire_c = 0.09d-4
 bt_max = 0.98d00
 bt_min = 0.85d00
 cli_scale = 0.033d00
 cmb_cmplt_fact = 0.5d00, 0.28d00
 cropfire_a1 = 1.6d-4
 lfuel = 105.d00
 non_boreal_peatfire_c = 0.17d-3
 occur_hi_gdp_tree = 0.33d00
 pot_hmn_ign_counts_alpha = 0.010d00
 rh_hgh = 80.0d00
 rh_low = 30.0d00
 ufuel = 1050.d00
/
&ch4finundated
 stream_fldfilename_ch4finundated = '{COMMON}/finundated_inversiondata_0.9x1.25_c170706.nc'
/
&clm_canopy_inparm
 leaf_mr_vcm = 0.015d00
/
{cfert}"""


def drv_in(name, ntasks=1):
    comps = ["atm", "cpl", "esp", "glc", "ice", "lnd", "ocn", "rof", "wav"]
    pes = ""
    for c in comps:
        if c != "cpl":
            pes += f'  {c}_layout = "concurrent"\n'
        pes += f"  {c}_ntasks = {ntasks}\n  {c}_nthreads = 1\n  {c}_pestride = 1\n  {c}_rootpe = 0\n"
    return f"""&cime_driver_inst
  ninst_driver = 1
/
&cime_pes
{pes}/
&esmf_inparm
  esmf_logfile_kind = "ESMF_LOGKIND_NONE"
/
&papi_inparm
  papi_ctr1_str = "PAPI_FP_OPS"
  papi_ctr2_str = "PAPI_NO_CTR"
  papi_ctr3_str = "PAPI_NO_CTR"
  papi_ctr4_str = "PAPI_NO_CTR"
/
&pio_default_inparm
  pio_async_interface = .false.
  pio_blocksize = -1
  pio_buffer_size_limit = -1
  pio_debug_level = 0
  pio_rearr_comm_enable_hs_comp2io = .true.
  pio_rearr_comm_enable_hs_io2comp = .false.
  pio_rearr_comm_enable_isend_comp2io = .false.
  pio_rearr_comm_enable_isend_io2comp = .true.
  pio_rearr_comm_fcd = "2denable"
  pio_rearr_comm_max_pend_req_comp2io = 0
  pio_rearr_comm_max_pend_req_io2comp = 64
  pio_rearr_comm_type = "p2p"
/
&prof_inparm
  profile_add_detail = .false.
  profile_barrier = .false.
  profile_depth_limit = 4
  profile_detail_limit = 2
  profile_disable = .false.
  profile_global_stats = .true.
  profile_outpe_num = 1
  profile_outpe_stride = 0
  profile_ovhd_measurement = .false.
  profile_papi_enable = .false.
  profile_single_file = .false.
  profile_timer = 4
/
&seq_cplflds_inparm
  flds_bgc_oi = .false.
  flds_co2_dmsa = .false.
  flds_co2a = .false.
  flds_co2b = .false.
  flds_co2c = .false.
  flds_wiso = .false.
  glc_nec = 10
  ice_ncat = 1
  nan_check_component_fields = .true.
  seq_flds_i2o_per_cat = .false.
/
&seq_cplflds_userspec
  cplflds_custom = ""
/
&seq_flux_mct_inparm
  seq_flux_atmocn_minwind = 0.5
  seq_flux_mct_albdif = 0.06
  seq_flux_mct_albdir = 0.07
/
&seq_infodata_inparm
  aoflux_grid = "ocn"
  aqua_planet = .false.
  aqua_planet_sst = 1
  atm_gnam = "CLM_USRDAT"
  bfbflag = .false.
  brnch_retain_casename = .false.
  budget_ann = 1
  budget_daily = 0
  budget_inst = 0
  budget_ltann = 1
  budget_ltend = 0
  budget_month = 1
  case_desc = "UNSET"
  case_name = "{name}_eCLMBGC"
  cime_model = "cesm"
  coldair_outbreak_mod = .true.
  cpl_decomp = 0
  cpl_seq_option = "CESM1_MOD"
  do_budgets = .false.
  do_histinit = .false.
  drv_threading = .false.
  eps_aarea = 9e-07
  eps_agrid = 1e-12
  eps_amask = 1e-13
  eps_frac = 1.0e-02
  eps_oarea = 0.1
  eps_ogrid = 0.01
  eps_omask = 1e-06
  flux_albav = .false.
  flux_convergence = 0.01
  flux_diurnal = .false.
  flux_epbal = "off"
  flux_max_iteration = 5
  force_stop_at = "month"
  glc_gnam = "null"
  glc_renormalize_smb = "on_if_glc_coupled_fluxes"
  gust_fac = 0.0D0
  histaux_a2x = .false.
  histaux_a2x1hr = .false.
  histaux_a2x1hri = .false.
  histaux_a2x24hr = .false.
  histaux_a2x3hr = .false.
  histaux_a2x3hrp = .false.
  histaux_double_precision = .false.
  histaux_l2x = .false.
  histaux_l2x1yrg = .false.
  histaux_r2x = .false.
  histavg_atm = .true.
  histavg_glc = .true.
  histavg_ice = .true.
  histavg_lnd = .true.
  histavg_ocn = .true.
  histavg_rof = .true.
  histavg_wav = .true.
  histavg_xao = .true.
  hostname = "jurecadc"
  ice_gnam = "null"
  info_debug = 1
  lnd_gnam = "CLM_USRDAT"
  logfilepostfix = ".log"
  max_cplstep_time = 0.0
  mct_usealltoall = .false.
  mct_usevector = .false.
  model_doi_url = "https://doi.org/10.5065/D67H1H0V"
  model_version = "eCLM_FYM_fixes"
  ocn_gnam = "null"
  orb_eccen = 1.e36
  orb_iyear = 2000
  orb_iyear_align = 2000
  orb_mode = "fixed_year"
  orb_mvelp = 1.e36
  orb_obliq = 1.e36
  outpathroot = "./"
  reprosum_diffmax = -1.0e-8
  reprosum_recompute = .false.
  reprosum_use_ddpdd = .false.
  restart_file = "str_undefined"
  rof_gnam = "null"
  run_barriers = .false.
  scmlat = -999.
  scmlon = -999.
  shr_map_dopole = .true.
  single_column = .false.
  start_type = "startup"
  tchkpt_dir = "./timing/checkpoints"
  tfreeze_option = "mushy"
  timing_dir = "./timing"
  username = "{USERNAME}"
  vect_map = "cart3d"
  wall_time_limit = -1.0
  wav_gnam = "null"
  wv_sat_scheme = "GoffGratch"
  wv_sat_table_spacing = 1.0D0
  wv_sat_transition_start = 20.0D0
  wv_sat_use_tables = .false.
/
&seq_timemgr_inparm
  atm_cpl_dt = 3600
  atm_cpl_offset = 0
  barrier_n = 1
  barrier_option = "ndays"
  barrier_ymd = -999
  calendar = "GREGORIAN"
  data_assimilation_atm = .false.
  data_assimilation_cpl = .false.
  data_assimilation_glc = .false.
  data_assimilation_ice = .false.
  data_assimilation_lnd = .false.
  data_assimilation_ocn = .false.
  data_assimilation_rof = .false.
  data_assimilation_wav = .false.
  end_restart = .true.
  esp_cpl_offset = 0
  esp_run_on_pause = .true.
  glc_avg_period = "yearly"
  glc_cpl_dt = 3600
  glc_cpl_offset = 0
  histavg_n = -999
  histavg_option = "never"
  histavg_ymd = -999
  history_n = -999
  history_option = "never"
  history_ymd = -999
  ice_cpl_dt = 3600
  ice_cpl_offset = 0
  lnd_cpl_dt = 3600
  lnd_cpl_offset = 0
  ocn_cpl_dt = 3600
  ocn_cpl_offset = 0
  pause_active_atm = .false.
  pause_active_cpl = .false.
  pause_active_glc = .false.
  pause_active_ice = .false.
  pause_active_lnd = .false.
  pause_active_ocn = .false.
  pause_active_rof = .false.
  pause_active_wav = .false.
  pause_n = 0
  pause_option = "never"
  restart_n = 5
  restart_option = "nyears"
  restart_ymd = -999
  rof_cpl_dt = 10800
  start_tod = 0
  start_ymd = {START_YEAR}0101
  stop_n = -999
  stop_option = "date"
  stop_ymd = {END_YEAR + 1}0101
  tprof_n = -999
  tprof_option = "never"
  tprof_ymd = -999
  wav_cpl_dt = 3600
  wav_cpl_offset = 0
/
"""


def drv_flds_in():
    return f"""&megan_emis_nl
  megan_factors_file = '{COMMON}/megan21_emis_factors_78pft_c20161108.nc'
  megan_specifier = 'ISOP = isoprene',
                    'C10H16 = pinene_a + carene_3 + thujene_a',
                    'CH3OH = methanol',
                    'CH2O = formaldehyde',
                    'CH3CHO = acetaldehyde',
                    'CH3COOH = acetic_acid',
                    'CH3COCH3 = acetone'
/
"""


def mosart_in():
    return f"""&mosart_inparm
  bypass_routing_option = "direct_in_place"
  coupling_period = 10800
  decomp_option = "roundrobin"
  delt_mosart = 3600
  do_rtm = .false.
  do_rtmflood = .false.
  finidat_rtm = "{COMMON}"
  ice_runoff = .true.
  qgwl_runoff_option = "threshold"
  rtmhist_mfilt = 1
  rtmhist_ndens = 1
  rtmhist_nhtfrq = 0
  smat_option = "Xonly"
/
"""


def modelio(comp, case):
    return f"""&modelio
  diri = "{case}"
  diro = "{case}/logs"
  logfile = "{comp}.log"
/
&pio_inparm
  pio_netcdf_format = "64bit_offset"
  pio_numiotasks = -99
  pio_rearranger = 1
  pio_root = 1
  pio_stride = 1
  pio_typename = "netcdf"
/
"""


def datm_in(dom):
    y = f"{START_YEAR} {START_YEAR} {END_YEAR}"
    return f"""&datm_nml
  decomp = "1d"
  factorfn = "null"
  force_prognostic_true = .false.
  iradsw = 1
  presaero = .true.
  restfilm = "undefined"
  restfils = "undefined"
  wiso_datm = .false.
/
&shr_strdata_nml
  datamode = "CLMNCEP"
  domainfile = "{dom}"
  dtlimit = 5.1, 5.1, 5.1, 5.1, 5.1
  fillalgo = "nn", "nn", "nn", "nn", "nn"
  fillmask = "nomask", "nomask", "nomask", "nomask", "nomask"
  readmode = "single", "single", "single", "single", "single"
  streams = "datm.streams.ERA5.solar.txt {y}",
            "datm.streams.ERA5.precip.txt {y}",
            "datm.streams.ERA5.other.txt {y}",
            "datm.streams.txt.presaero.clim_2000 1 2000 2000",
            "datm.streams.txt.topo.observed 1 1 1"
  taxmode = "cycle", "cycle", "cycle", "cycle", "cycle"
  tintalgo = "linear", "nearest", "linear", "nearest", "nearest"
  vectors = "null"
/
"""


def stream(dom_vars, dom_path, dom_file, fld_vars, fld_path, fld_files):
    ind = "\n      "
    return f"""<?xml version="1.0"?>
<file id="stream" version="1.0">
  <dataSource>
    GENERIC
  </dataSource>
  <domainInfo>
    <variableNames>
      {ind.join(dom_vars)}
    </variableNames>
    <filePath>
      {dom_path}
    </filePath>
    <fileNames>
      {dom_file}
    </fileNames>
  </domainInfo>
  <fieldInfo>
    <variableNames>
      {ind.join(fld_vars)}
    </variableNames>
    <filePath>
      {fld_path}
    </filePath>
    <fileNames>
      {ind.join(fld_files)}
    </fileNames>
    <offset>
      0
    </offset>
  </fieldInfo>
</file>
"""


def stream_files(dom):
    months = [f"{y}-{m:02d}.nc" for y in range(START_YEAR, END_YEAR + 1) for m in range(1, 13)]
    months.append(f"{END_YEAR + 1}-01.nc")       # interpolation across the last time step
    dvars = ["time    time", "xc      lon", "yc      lat", "area    area", "mask    mask"]
    other = ["TBOT       tbot", "WIND       wind", "QBOT       shum", "PSRF       pbot", "FLDS       lwdn"]
    if ZBOT_FROM_FORCING:
        other.append("ZBOT       zbot")
    dpath, dfile = os.path.dirname(dom), os.path.basename(dom)
    aero = "aerosoldep_WACCM.ensmean_monthly_hist_1849-2015_0.9x1.25_CMIP6_c180926.nc"
    topo = "topodata_0.9x1.25_USGS_070110_stream_c151201.nc"
    return {
        "datm.streams.ERA5.solar.txt":  stream(dvars, dpath, dfile, ["FSDS       swdn"], FORC_DIR, months),
        "datm.streams.ERA5.precip.txt": stream(dvars, dpath, dfile, ["PRECTmms   precn"], FORC_DIR, months),
        "datm.streams.ERA5.other.txt":  stream(dvars, dpath, dfile, other, FORC_DIR, months),
        "datm.streams.txt.presaero.clim_2000": stream(
            ["time    time", "lon     lon", "lat     lat", "area    area", "mask    mask"], COMMON, aero,
            ["BCDEPWET   bcphiwet", "BCPHODRY   bcphodry", "BCPHIDRY   bcphidry",
             "OCDEPWET   ocphiwet", "OCPHIDRY   ocphidry", "OCPHODRY   ocphodry",
             "DSTX01WD   dstwet1", "DSTX01DD   dstdry1", "DSTX02WD   dstwet2", "DSTX02DD   dstdry2",
             "DSTX03WD   dstwet3", "DSTX03DD   dstdry3", "DSTX04WD   dstwet4", "DSTX04DD   dstdry4"],
            COMMON, [aero]),
        "datm.streams.txt.topo.observed": stream(
            ["time    time", "LONGXY  lon", "LATIXY  lat", "area    area", "mask    mask"], COMMON, topo,
            ["TOPO    topo"], COMMON, [topo]),
    }


def eclm_job(name, case):
    return f"""#!/usr/bin/env bash
#SBATCH --job-name={name[:20]}
#SBATCH --time={WALLTIME}
#SBATCH --output=logs/%j.eclm.out
#SBATCH --error=logs/%j.eclm.err
set -eo pipefail

ECLM_EXE={ECLM_EXE}
ECLM_LOADENVS={ECLM_ENV}
CASE_DIR={case}

[[ ! -f ${{ECLM_LOADENVS}} ]] && echo "ERROR: ${{ECLM_LOADENVS}} not found" && exit 1
[[ ! -f ${{ECLM_EXE}} ]]      && echo "ERROR: ${{ECLM_EXE}} not found"      && exit 1

cd ${{CASE_DIR}}
source ${{ECLM_LOADENVS}}
export HDF5_USE_FILE_LOCKING=FALSE

NTASKS_TOTAL=$(( SLURM_NNODES * SLURM_NTASKS_PER_NODE ))
LOGID=${{SLURM_JOB_ID:-$(date +%Y-%m-%d_%H.%M.%S)}}
mkdir -p logs timing/checkpoints
LOGDIR=$(realpath logs)
for comp in atm cpl esp glc ice lnd ocn rof wav; do
  sed -i "s#diro.*#diro = \\"$LOGDIR\\"#"                           ${{comp}}_modelio.nml
  sed -i "s#logfile.*#logfile = \\"$LOGID.comp_${{comp}}.log\\"#"    ${{comp}}_modelio.nml
  sed -i "s#pio_numiotasks.*#pio_numiotasks = ${{NTASKS_TOTAL}}#"   ${{comp}}_modelio.nml
  sed -i "s#${{comp}}_ntasks.*#${{comp}}_ntasks = ${{NTASKS_TOTAL}}#" drv_in
done
echo "case {name}  tasks ${{NTASKS_TOTAL}}  exe ${{ECLM_EXE}}"
srun ${{ECLM_EXE}}
"""


def submit_sh():
    return f"""#!/usr/bin/env bash
set -eo pipefail
cd "$(dirname "$0")"
sbatch --account {ACCOUNT} --partition {PARTITION} --nodes 1 --ntasks-per-node 1 eclm.job
"""


# =============================================================================
# build one case
# =============================================================================
def build(key):
    d = CASE_DEFS[key]
    case = f"{CASES}/{d['name']}"
    print(f"\n=== {key}: {case}")
    surf, dom = check_inputs(d)
    if os.path.exists(case):
        if not OVERWRITE:
            raise SystemExit(f"{case} exists; remove it or set OVERWRITE = True")
        for f in Path(case).iterdir():          # keep the folder, replace the case files
            if f.is_file() and not f.name.endswith(".nc"):
                f.unlink()
    Path(case, "logs").mkdir(parents=True, exist_ok=True)
    Path(case, "timing", "checkpoints").mkdir(parents=True, exist_ok=True)

    write(f"{case}/lnd_in", lnd_in(d, surf, dom))
    write(f"{case}/drv_in", drv_in(d["name"]))
    write(f"{case}/drv_flds_in", drv_flds_in())
    write(f"{case}/mosart_in", mosart_in())
    write(f"{case}/datm_in", datm_in(dom))
    for fn, txt in stream_files(dom).items():
        write(f"{case}/{fn}", txt)
    for comp in ("atm", "cpl", "esp", "glc", "ice", "lnd", "ocn", "rof", "wav"):
        write(f"{case}/{comp}_modelio.nml", modelio(comp, case))
    write(f"{case}/eclm.job", eclm_job(d["name"], case), 0o755)
    write(f"{case}/submit.sh", submit_sh(), 0o755)

    print(f"   surface   {os.path.basename(surf)}")
    print(f"   domain    {os.path.basename(dom)}")
    print(f"   paramfile {os.path.basename(d['paramfile'])}")
    print(f"   switches  use_cfert={fl(d['use_cfert'])} use_covercropping={fl(d['use_covercropping'])} "
          f"use_fruittree={fl(d['use_fruittree'])}")
    if d["rotation"]:
        print(f"   rotation  {os.path.basename(d['rotation'])}")
    print(f"   period    {START_YEAR}-01-01 .. {END_YEAR + 1}-01-01, start from {os.path.basename(FINIDAT)} (interpolated), ERA5 from {FORC_DIR}")
    print(f"   files     {', '.join(sorted(p.name for p in Path(case).iterdir() if p.is_file()))}")
    print(f"   submit:   cd {case} && ./submit.sh")


if __name__ == "__main__":
    which = [a for a in sys.argv[1:] if a in CASE_DEFS] or list(CASE_DEFS)
    for k in which:
        build(k)
