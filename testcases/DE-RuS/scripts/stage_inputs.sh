#!/bin/bash
# stage_inputs.sh -- copy the inputs of the Selhausen test cases into
# eCLM_FYM_testcase/inputs. ERA5 forcing and the shared data (snow, ndep,
# aerosol, topography, ...) stay where they are and are read in place.
set -uo pipefail

P=/p/project1/cjicg41/jicg4180
T=$P/eCLM_FYM_testcase
PDAF_IN=$P/TSMP-PDAF-testcases/eclm_pdaf_derusww/input_clm          # DE-RuS domain, surface, spun-up restart
ROT_CASE=/p/scratch/cjibg36/jibg3676/JR_DE-RuS_transient/JR_DE-RuS_rotation_phfix   # realistic rotation

mkdir -p $T/inputs $T/scripts $T/cases

# realistic rotation file used by the working rotation case
ROT=$(grep -oP "^\s*transient_landuse_file\s*=\s*['\"]\K[^'\"]+" $ROT_CASE/lnd_in | head -1)

copy() {   # copy <source> [<target name>]
  local src=$1 dst=$T/inputs/${2:-$(basename "$1")}
  if [ -f "$src" ]; then cp -p "$src" "$dst" && echo "copied  $(basename "$dst")"
  else echo "MISSING $src"; fi
}

copy $PDAF_IN/domain.lnd.DE-RuS.240717.nc
copy $PDAF_IN/surfdata_1x1_DE-RuS_hist_78pfts_CMIP6_simyr2005_c240813_WWrainfed.nc
copy $PDAF_IN/CLM51PT_DE-RuS_BGC.clm2.r.1301-01-01-00000.nc
copy $P/clm5_params_manunitro0004_default.nc                                   # stock, 79 PFTs
copy $P/clm5_params_rotation_SBtuned_WBfromWW_CCtuned_v1_WBww_cc81.nc          # 81 PFTs
copy "$ROT" derus_rotation_landuse.nc                                           # input of make_cc_landuse.py

echo; ls -l $T/inputs
