#!/usr/bin/env python3
"""
apply_fym_fixes_round23.py -- eCLM_FYM fixes, rounds 2 and 3.

APPLY THIS ON TOP OF apply_fym_fixes.py (round 1), which you have already run.
Four further defects, all silent at default settings:

  1. Fire parameters (cc_*, fm_*, fsr_pft, fd_pft) and the woody allometry
     parameters taper and nstem were read inside the use_fruittree block and
     zeroed in its else branch. At the default use_fruittree = .false. this
     disabled fire entirely and made the tree/shrub height allometry
         htop = (3*deadstemc*taper^2 / (pi*nstem*dwood))^(1/3)
     evaluate 0/0 for every woody PFT. taper and nstem now fall back to the
     base model's hardwired values when the parameter file lacks them.
  2. The mpi_bcast of use_grainproduct was lost, so only rank 0 ever saw
     use_grainproduct = .true. -- rank-dependent grain C and N routing.
  3. The name-resolved known-CFT list omitted maize, spring barley and winter
     rye, all of which appear in the German rotations.
  4. manure_apply_month > 0 never fired: the gate sat inside the once-per-season
     leaf-emergence block, so a fixed calendar date essentially never coincided
     with it and the manure was silently never applied.

Every change is tagged "tboas-fix" in the source.

Usage, from the top of your eCLM working tree:

    git checkout eCLM_FYM_fixes                  # the branch you already patched
    python3 apply_fym_fixes_round23.py --check   # dry run, report only
    python3 apply_fym_fixes_round23.py           # apply
    git diff                                     # review
    git commit -am "Fire/allometry, grainproduct bcast, CFT list, manure date"

Anchored on surrounding context, not line numbers, so local edits elsewhere in
these files do not matter. Idempotent: re-running reports "already applied" and
changes nothing. Refuses to write anything unless every edit can be placed.
"""

import argparse
import os
import sys

# ---------------------------------------------------------------------------
# (old_block, new_block) pairs. Each old_block is verified to occur exactly
# once in the pristine eCLM_FYM version of its file.
# ---------------------------------------------------------------------------
EDITS = {
 "src/clm5/biogeochem/CNPhenologyMod.F90": [
  [
   "         g = patch%gridcell(p)\n         h = inhemi(p)\n\n         if (perennial(ivt(p)) == 0._r8) then\n                 ! background litterfall and transfer rates; long growing season factor\n                 bglfr(p) = 0._r8 ! this value changes later in a crop's life cycle",
   "         g = patch%gridcell(p)\n         h = inhemi(p)\n\n         !--------------------------------------------------------------------\n         ! tboas-fix: calendar-date manure application.\n         !\n         ! manure_apply_month = 0 keeps the original behaviour -- the organic C\n         ! and N are released at leaf-emergence onset, in the phase-2 block\n         ! further down. For manure_apply_month > 0 the release must NOT be tied\n         ! to that block: it fires on a single timestep once per season, so a\n         ! fixed calendar date would essentially never coincide with it and the\n         ! manure was silently never applied. That case is handled here instead,\n         ! which is reached on every timestep of every crop patch in the filter,\n         ! perennials included (FruitTreePhenology writes no fertC/fertN of its\n         ! own, so this is also the only manure path a fruit tree ever sees).\n         !\n         ! Only the organic C and N are date-driven. The ammoniacal fraction\n         ! stays on the standard fertiliser schedule, metered from onset over\n         ! ndays_on, because that is plant-available N and CLM5 meters all\n         ! mineral fertiliser that way.\n         !--------------------------------------------------------------------\n         if (use_cfert .and. manure_apply_month > 0) then\n            if (kmo == manure_apply_month .and. kda == manure_apply_day .and. &\n                mcsec == 0) then\n               if (manure_freq_years <= 1 .or. &\n                   mod(kyr, manure_freq_years) == 1) then\n                  manureN_tot = manunitro(ivt(p)) * 1000._r8\n                  fertN(p)    = manureN_tot * (1._r8 - manure_nh4_frac) / dtrad\n                  fertC(p)    = fertN(p) * manure_CN_ratio\n               end if\n            end if\n         end if\n\n         if (perennial(ivt(p)) == 0._r8) then\n                 ! background litterfall and transfer rates; long growing season factor\n                 bglfr(p) = 0._r8 ! this value changes later in a crop's life cycle"
  ],
  [
   "                  ! Use kyr modulo so year 2009->1, 2010->2 etc; fires when remainder=1.\n                  ! Check timing: manure_apply_month=0 means apply at planting onset,\n                  ! >0 means only on that calendar date.\n                  apply_manure = .false.\n                  if (use_cfert .and. ndays_on > 0) then\n                     if (manure_freq_years <= 1 .or. &\n                         mod(kyr, manure_freq_years) == 1) then\n                        if (manure_apply_month == 0 .or. &\n                            (kmo == manure_apply_month .and. kda == manure_apply_day)) then\n                           apply_manure = .true.\n                        end if\n                     end if\n                  end if\n",
   "                  ! Use kyr modulo so year 2009->1, 2010->2 etc; fires when remainder=1.\n                  ! Check timing: manure_apply_month=0 means apply at planting onset,\n                  ! >0 means only on that calendar date.\n                  ! tboas-fix: only the \"apply at planting onset\" case is handled\n                  ! here. manure_apply_month > 0 is handled on its own calendar\n                  ! date at the top of the patch loop, so it must not also fire\n                  ! here or the manure would be applied twice.\n                  apply_manure = .false.\n                  if (use_cfert .and. ndays_on > 0 .and. manure_apply_month == 0) then\n                     if (manure_freq_years <= 1 .or. &\n                         mod(kyr, manure_freq_years) == 1) then\n                        apply_manure = .true.\n                     end if\n                  end if\n"
  ],
  [
   "                        ! ammoniacal fraction of the manure N is immediately\n                        ! plant-available. The organic remainder travels with the\n                        ! manure C into the litter pools (CNCSoilFert) and is\n                        ! mineralised by the decomposition cascade, so it must NOT\n                        ! also be added to the mineral pool here. Before this fix\n                        ! the full manure N was added as mineral N AND the same N\n                        ! was used a second time, x manure_CN_ratio, to size an\n                        ! N-free carbon pulse.\n                        if (apply_manure) then\n                           fert(p) = (manureN_tot * manure_nh4_frac + fertnitro(p)) / fert_counter(p)\n                        else\n                           fert(p) = fertnitro(p) / fert_counter(p)",
   "                        ! ammoniacal fraction of the manure N is immediately\n                        ! plant-available. The organic remainder travels with the\n                        ! manure C into the litter pools (CNCSoilFert) and is\n                        ! mineralised by the decomposition cascade, so it must not\n                        ! also be added to the mineral pool here.\n                        ! The ammoniacal N follows the same every-N-years gate as\n                        ! the carbon, whichever release date is in use.\n                        if (manure_freq_years <= 1 .or. &\n                            mod(kyr, manure_freq_years) == 1) then\n                           fert(p) = (manureN_tot * manure_nh4_frac + fertnitro(p)) / fert_counter(p)\n                        else\n                           fert(p) = fertnitro(p) / fert_counter(p)"
  ]
 ],
 "src/clm5/main/controlMod.F90": [
  [
   "    call mpi_bcast (covercrop_paramfile,    len(covercrop_paramfile),    MPI_CHARACTER, 0, mpicom, ier)  ! tboas\n    call mpi_bcast (transient_landuse_file, len(transient_landuse_file), MPI_CHARACTER, 0, mpicom, ier)  ! tboas\n    call mpi_bcast (use_fertilizer, 1, MPI_LOGICAL, 0, mpicom, ier)\n    call mpi_bcast (use_cfert,       1, MPI_LOGICAL, 0, mpicom, ier)  ! tboas\n    call mpi_bcast (manure_CN_ratio,        1, MPI_REAL8, 0, mpicom, ier)  ! tboas\n    call mpi_bcast (manure_fmet,            1, MPI_REAL8, 0, mpicom, ier)  ! tboas",
   "    call mpi_bcast (covercrop_paramfile,    len(covercrop_paramfile),    MPI_CHARACTER, 0, mpicom, ier)  ! tboas\n    call mpi_bcast (transient_landuse_file, len(transient_landuse_file), MPI_CHARACTER, 0, mpicom, ier)  ! tboas\n    call mpi_bcast (use_fertilizer, 1, MPI_LOGICAL, 0, mpicom, ier)\n    ! tboas-fix: this broadcast was lost. use_grainproduct is read on the master\n    ! rank only, so without it every other rank kept the .false. default and\n    ! routed harvested grain C and N to litter while rank 0 sent it to the crop\n    ! product pool -- rank- and decomposition-dependent results.\n    call mpi_bcast (use_grainproduct, 1, MPI_LOGICAL, 0, mpicom, ier)\n    call mpi_bcast (use_cfert,       1, MPI_LOGICAL, 0, mpicom, ier)  ! tboas\n    call mpi_bcast (manure_CN_ratio,        1, MPI_REAL8, 0, mpicom, ier)  ! tboas\n    call mpi_bcast (manure_fmet,            1, MPI_REAL8, 0, mpicom, ier)  ! tboas"
  ]
 ],
 "src/clm5/main/pftconMod.F90": [
  [
   "    integer            :: dimid                ! netCDF dimension id\n    integer            :: npft                 ! number of pfts on pft-physiology file\n    logical            :: readv                ! read variable in or not\n    character(len=32)  :: subname = 'InitRead' ! subroutine name\n    character(len=pftname_len) :: expected_pftnames(0:mxpft)\n    character(len=512) :: msg",
   "    integer            :: dimid                ! netCDF dimension id\n    integer            :: npft                 ! number of pfts on pft-physiology file\n    logical            :: readv                ! read variable in or not\n    logical            :: readv_taper, readv_nstem ! tboas-fix: optional woody allometry params\n    character(len=32)  :: subname = 'InitRead' ! subroutine name\n    character(len=pftname_len) :: expected_pftnames(0:mxpft)\n    character(len=512) :: msg"
  ],
  [
   "       call ncd_io('prune_fr', this%prune_fr, 'read', ncid, readvar=readv)\n       if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n   \n       call ncd_io('nstem', this%nstem, 'read', ncid, readvar=readv)\n       if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n   \n       call ncd_io('taper', this%taper, 'read', ncid, readvar=readv)\n       if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n   \n       call ncd_io('cc_leaf', this% cc_leaf, 'read', ncid, readvar=readv)\n       if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n   \n       call ncd_io('cc_lstem', this%cc_lstem, 'read', ncid, readvar=readv)\n       if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n   \n       call ncd_io('cc_dstem', this%cc_dstem, 'read', ncid, readvar=readv)\n       if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n   \n       call ncd_io('cc_other', this%cc_other, 'read', ncid, readvar=readv)\n       if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n   \n       call ncd_io('fm_leaf', this% fm_leaf, 'read', ncid, readvar=readv)\n       if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n   \n       call ncd_io('fm_lstem', this%fm_lstem, 'read', ncid, readvar=readv)\n       if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n   \n       call ncd_io('fm_dstem', this%fm_dstem, 'read', ncid, readvar=readv)\n       if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n   \n       call ncd_io('fm_other', this%fm_other, 'read', ncid, readvar=readv)\n       if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n   \n       call ncd_io('fm_root', this% fm_root, 'read', ncid, readvar=readv)\n       if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n   \n       call ncd_io('fm_lroot', this%fm_lroot, 'read', ncid, readvar=readv)\n       if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n   \n       call ncd_io('fm_droot', this%fm_droot, 'read', ncid, readvar=readv)\n       if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n   \n       call ncd_io('fsr_pft', this% fsr_pft, 'read', ncid, readvar=readv)\n       if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n   \n       call ncd_io('fd_pft', this%  fd_pft, 'read', ncid, readvar=readv)\n       if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n   \n       call ncd_io('planting_temp', this%planttemp, 'read', ncid, readvar=readv)\n       if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n   ",
   "       call ncd_io('prune_fr', this%prune_fr, 'read', ncid, readvar=readv)\n       if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n   \n       call ncd_io('planting_temp', this%planttemp, 'read', ncid, readvar=readv)\n       if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n   "
  ],
  [
   "       if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n    else\n       this%prune_fr(:)      = 0._r8\n       this%nstem(:)         = 0._r8\n       this%cc_leaf(:)       = 0._r8\n       this%fm_leaf(:)       = 0._r8\n       this%fm_root(:)       = 0._r8\n       this%fsr_pft(:)       = 0._r8\n       this%fd_pft(:)        = 0._r8\n       this%taper(:) = 0._r8\n       this%cc_lstem(:) = 0._r8\n       this%cc_dstem(:) = 0._r8\n       this%cc_other(:) = 0._r8\n       this%fm_lstem(:) = 0._r8\n       this%fm_dstem(:) = 0._r8\n       this%fm_other(:) = 0._r8\n       this%fm_lroot(:) = 0._r8\n       this%fm_droot(:) = 0._r8\n    end if\n    ! Read crop planting/harvest params for all crops (not fruittree-specific) --- tboas\n    call ncd_io('planting_temp', this%planttemp, 'read', ncid, readvar=readv)\n    if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))",
   "       if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n    else\n       this%prune_fr(:)      = 0._r8\n    end if\n\n    !--------------------------------------------------------------------------\n    ! tboas-fix: fire behaviour and woody allometry are NOT fruit-tree features.\n    ! These parameters used to be read inside the use_fruittree block and zeroed\n    ! in its else branch, so with the default use_fruittree = .false. every\n    ! combustion completeness and fire mortality parameter was identically zero\n    ! (fire silently disabled), and taper = nstem = 0 made the woody height\n    ! allometry\n    !     htop = (3*deadstemc*taper^2 / (pi*nstem*dwood))^(1/3)\n    ! evaluate 0/0 for every tree and shrub. They are read unconditionally now,\n    ! as in the base model.\n    !--------------------------------------------------------------------------\n    call ncd_io('cc_leaf',  this%cc_leaf,  'read', ncid, readvar=readv)\n    if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n    call ncd_io('cc_lstem', this%cc_lstem, 'read', ncid, readvar=readv)\n    if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n    call ncd_io('cc_dstem', this%cc_dstem, 'read', ncid, readvar=readv)\n    if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n    call ncd_io('cc_other', this%cc_other, 'read', ncid, readvar=readv)\n    if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n    call ncd_io('fm_leaf',  this%fm_leaf,  'read', ncid, readvar=readv)\n    if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n    call ncd_io('fm_lstem', this%fm_lstem, 'read', ncid, readvar=readv)\n    if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n    call ncd_io('fm_dstem', this%fm_dstem, 'read', ncid, readvar=readv)\n    if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n    call ncd_io('fm_other', this%fm_other, 'read', ncid, readvar=readv)\n    if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n    call ncd_io('fm_root',  this%fm_root,  'read', ncid, readvar=readv)\n    if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n    call ncd_io('fm_lroot', this%fm_lroot, 'read', ncid, readvar=readv)\n    if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n    call ncd_io('fm_droot', this%fm_droot, 'read', ncid, readvar=readv)\n    if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n    call ncd_io('fsr_pft',  this%fsr_pft,  'read', ncid, readvar=readv)\n    if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n    call ncd_io('fd_pft',   this%fd_pft,   'read', ncid, readvar=readv)\n    if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))\n\n    ! taper and nstem are optional: the fruit-tree parameter files supply them,\n    ! the standard CLM5 file does not. The fallback is applied further down,\n    ! once the shrub PFT indices have been resolved from pftname.\n    call ncd_io('taper', this%taper, 'read', ncid, readvar=readv_taper)\n    call ncd_io('nstem', this%nstem, 'read', ncid, readvar=readv_nstem)\n    ! Read crop planting/harvest params for all crops (not fruittree-specific) --- tboas\n    call ncd_io('planting_temp', this%planttemp, 'read', ncid, readvar=readv)\n    if ( .not. readv ) call endrun(msg=' ERROR: error in reading in pft data'//errMsg(sourcefile, __LINE__))"
  ],
  [
   "    npcropmin            = ntmp_corn            ! first prognostic crop\n    npcropmax            = mxpft                ! last prognostic crop in list\n\n    call this%set_is_pft_known_to_model()\n    call this%set_num_cfts_known_to_model()\n",
   "    npcropmin            = ntmp_corn            ! first prognostic crop\n    npcropmax            = mxpft                ! last prognostic crop in list\n\n    ! tboas-fix: deferred fallback for the optional woody-allometry parameters.\n    ! Placed here because it needs nbrdlf_evr_shrub / nbrdlf_dcd_brl_shrub, which\n    ! are only resolved by the pftname loop above. Values are the ones the base\n    ! model hardwired: taper 200, shrubs 10, stocking 1000 stems per hectare.\n    if ( .not. readv_taper ) then\n       this%taper(:) = 200._r8\n       this%taper(nbrdlf_evr_shrub:nbrdlf_dcd_brl_shrub) = 10._r8\n       if (masterproc) write(iulog,*) trim(subname)// &\n            ': taper absent from the parameter file - using base-model values (200, shrubs 10)'\n    end if\n    if ( .not. readv_nstem ) then\n       this%nstem(:) = 0.1_r8\n       if (masterproc) write(iulog,*) trim(subname)// &\n            ': nstem absent from the parameter file - using base-model stocking (1000 ha-1)'\n    end if\n\n    call this%set_is_pft_known_to_model()\n    call this%set_num_cfts_known_to_model()\n"
  ],
  [
   "    !\n    ! !LOCAL VARIABLES:\n    integer :: m, merge_type\n    integer :: extra_known_pft(10)   ! tboas-fix: PFTs marked known by name, not by literal index\n    character(len=512) :: msg        ! tboas-fix\n\n    character(len=*), parameter :: subname = 'set_is_pft_known_to_model'",
   "    !\n    ! !LOCAL VARIABLES:\n    integer :: m, merge_type\n    integer :: extra_known_pft(16)   ! tboas-fix: PFTs marked known by name, not by literal index\n    character(len=512) :: msg        ! tboas-fix\n\n    character(len=*), parameter :: subname = 'set_is_pft_known_to_model'"
  ],
  [
   "    ! ordering changes -- e.g. the 81-PFT covercrop_paramfile versus the standard\n    ! file -- instead of silently marking the wrong slots.\n    !\n    ! Names, from expected_pftnames: winter_barley, irrigated_winter_barley,\n    ! potatoes, irrigated_potatoes, rapeseed, irrigated_rapeseed, sugarbeet,\n    ! irrigated_sugarbeet, covercrop_1, covercrop_2.\n    !--------------------------------------------------------------------------\n    extra_known_pft = (/ nwbarley,  nirrig_wbarley,   &\n                         npotatoes, nirrig_potatoes,  &\n                         nrapeseed, nirrig_rapeseed,  &\n                         nsugarbeet, nirrig_sugarbeet, &\n                         ncovercrop_1, ncovercrop_2 /)\n",
   "    ! ordering changes -- e.g. the 81-PFT covercrop_paramfile versus the standard\n    ! file -- instead of silently marking the wrong slots.\n    !\n    ! The list covers every CFT used in the German rotations: maize, spring\n    ! barley, winter barley, winter rye, potatoes, rapeseed, sugar beet (each\n    ! rainfed + irrigated) and the two cover crops. Extend it here when a new\n    ! CFT enters a rotation, using the n<crop> name-resolved index.\n    !--------------------------------------------------------------------------\n    extra_known_pft = (/ ntmp_corn,  nirrig_tmp_corn,  &   ! maize\n                         nbarley,    nirrig_barley,    &   ! spring barley\n                         nwbarley,   nirrig_wbarley,   &   ! winter barley\n                         nwrye,      nirrig_wrye,      &   ! winter rye\n                         npotatoes,  nirrig_potatoes,  &\n                         nrapeseed,  nirrig_rapeseed,  &\n                         nsugarbeet, nirrig_sugarbeet, &\n                         ncovercrop_1, ncovercrop_2 /)\n"
  ]
 ]
}

README = '# eCLM_FYM — correctness fixes before production runs\n\nBranch: `eCLM_FYM_fixes` (branched from `eCLM_FYM`)\nAll changes are marked in the source with `tboas-fix`.\n\nVerified: RELEASE and DEBUG builds complete and link (GCC 13, OpenMPI, netCDF 4.9.2,\nPnetCDF 1.12.3).\n\n---\n\n## 1. CropType restart state (`src/clm5/biogeochem/CropType.F90`)\n\nThe 12 patch variables added for winter-cereal cold hardening and perennial crop\nage were never written to the restart file. They initialise to `spval` (~1e36)\nand `huge(1)`, so any restart during hardening or during a perennial\'s growing\nseason fed garbage into\n\n    rateh = Hparam*(10-tcrown)*(lt50-lt50max)          (CNPhenologyMod:~3324)\n    fsurv = 2**(-(|tcrown|/|lt50|)**4)\n    idpp  = dayspyr*(kyr-yrop) + jday - idop           (CNPhenologyMod:~1802, ~3675)\n\n`yrop` is an integer, so `kyr - huge(1)` overflowed.\n\n`yrop`, `lt50`, `wdd`, `rateh`, `rated`, `rates`, `rater`, `fsurv`, `accfsurv`,\n`countfsurv`, `ck` and `tcrown` are now restarted. Reading a pre-fix restart file\nis handled: `yrop` falls back to the current year and the hardening state falls\nback to the values `CropPhenology` assigns at planting (`lt50=-5`, `fsurv=1`,\n`accfsurv=1`, `countfsurv=1`, rates `=0`). Both fallbacks log on `masterproc`.\n\n**This is the fix that matters most for spinup**, because a long spinup is by\ndefinition a restart chain.\n\n## 2. Manure nitrogen was counted twice\n\n`manunitro(ivt(p))` was applied in full as immediately-available mineral N\n*and* used again, multiplied by `manure_CN_ratio`, to size a pulse of organic\ncarbon that carried no nitrogen at all.\n\nNow, when `use_cfert = .true.`:\n\n* `manure_nh4_frac` (new, default **0.25**) of the manure N goes to the mineral\n  pool on the existing fertiliser schedule — the ammoniacal fraction.\n* the remaining `(1 - manure_nh4_frac)` enters the litter pools as organic N\n  together with the manure C, at exactly `manure_CN_ratio`, and is mineralised\n  by the decomposition cascade. This is the DNDC/DayCent convention.\n* the manure C is sized from the **organic** N only, so no nitrogen is used twice.\n* the `manure_freq_years` / `manure_apply_month` gate now applies to the mineral\n  part as well. Previously the gate only governed the carbon, so manure N was\n  applied every year even in years when no manure carbon was.\n\nWith `use_cfert = .false.` the behaviour is unchanged: `manunitro` is treated\npurely as mineral fertiliser N, exactly as in stock CLM5.\n\nTypical `manure_nh4_frac`: ~0.25 solid farmyard manure, ~0.5–0.6 cattle/pig slurry.\n\nNew patch flux `fertN_patch` (history field `Norg_FERT`, gN/m²/s, inactive by\ndefault) mirrors the existing `fertC_patch` / `Corg_FERT`, and is restarted.\n\n## 3. Mass-conservation checks restored\n\n`CNBalanceCheckMod` had its abort thresholds hardcoded to `100` gC and gN\nm⁻² per timestep — roughly a season of NPP, i.e. the check was off. They are\nback at the CLM5 default `1e-7`, now via `cn_balance_tol_c` / `cn_balance_tol_n`\nso a tolerance can be widened *deliberately and visibly* while debugging. Any\nvalue above `1e-6` prints a "do not use for production" warning at startup.\n\nThe underlying imbalance is also fixed. `covercrop_switch_ivt` set\n`xsmrpool_patch(p) = 0`, and `xsmrpool` is inside `totc_patch` — so that\nstatement destroyed carbon (or created it, when the pool held a respiration\ndebt) with no matching flux. It now moves into `xsmrpool_loss_patch`, which is\nalso inside `totc_patch`, and `CNCStateUpdate1Mod` releases it through\n`xsmrpool_to_atm` — a flux the C balance already counts as an output. A branch\nwas added there so the pool still drains when `dribble_crophrv_xsmrpool_2atm`\nis off, which is the default.\n\nThe manure C and N balance terms are now aggregated over active patches only,\nmatching how `CNCSoilFert` actually applies them.\n\n## 4. Out-of-bounds write on the PFT table (`pftconMod.F90`)\n\n`set_is_pft_known_to_model` marked literal indices `27, 28, 55, 56, 59, 60, 65,\n66, 78, 79`. `mxpft = 78` and the array is allocated `(0:mxpft)`, so **index 79\nwas out of bounds** — trapped in DEBUG, silent heap corruption in RELEASE. And\nper `expected_pftnames`, `covercrop_1`/`covercrop_2` are at 77/78, not 78/79, so\nthe cover-crop pair was off by one and `covercrop_1` was never marked.\n\nThe list is now resolved by name (`nwbarley`, `nirrig_wbarley`, `npotatoes`,\n`nirrig_potatoes`, `nrapeseed`, `nirrig_rapeseed`, `nsugarbeet`,\n`nirrig_sugarbeet`, `ncovercrop_1`, `ncovercrop_2`) using the same idiom already\nused for `apple` and `covercrop_1`, so it survives a change of parameter file.\nEach resolved index is range-checked against `[npcropmin, mxpft]` and echoed to\nthe log with the PFT name found there.\n\n> Please confirm this name list is what was intended. It was reverse-engineered\n> from the literal indices against `expected_pftnames`.\n\n## 5. Uninitialised landunit index (`CNVegCarbonStateType.F90`)\n\nIn the AD-spinup reseed block, `lun%itype(l)` was read one statement *before*\n`l = patch%landunit(i)` was assigned, so it used the previous loop iteration\'s\nvalue. `l = patch%landunit(i)` now comes first. Confirmed with gfortran: the\npre-fix file emits `\'l\' may be used uninitialized` at that line; the fixed file\ndoes not.\n\n`deadstemc_soy` / `deadstemc_storage_soy` / `deadstemn_soy` are also now included\nin the x10 / ÷10 AAD-spinup rescaling applied to `deadstemc` / `deadstemn`, since\nthey are compared against those pools.\n\n## 6. Per-patch debug writes\n\n15 `write(iulog,*)` statements in `dynHarvestMod`, `dynCovercropFileMod`,\n`CNPhenologyMod` and `CNBalanceCheckMod` fired once per patch, from every MPI\nrank, with no `masterproc` guard — on rotation dates that is O(10⁵) lines per\nrank at 1 km, and the `coldtolerance` and `cbalance warning` traces fired every\ntimestep.\n\nThey are now behind `debug_covercrop`, a `logical, parameter` in `clm_varctl`\n(default `.false.`), so the compiler removes them entirely. Set it to `.true.`\nand rebuild for single-point debugging.\n\n---\n\n## New namelist variables (`&cfert_inparm`)\n\n| Variable | Type | Default | Meaning |\n|---|---|---|---|\n| `manure_nh4_frac` | real | 0.25 | Ammoniacal fraction of applied manure N. The rest becomes organic N in litter. Range-checked to [0,1]. |\n| `cn_balance_tol_c` | real | 1e-7 | C mass-conservation abort threshold, gC/m²/timestep. |\n| `cn_balance_tol_n` | real | 1e-7 | N mass-conservation abort threshold, gN/m²/timestep. |\n\nThe Python namelist generator does not need to know about these; the Fortran\ndefaults apply when they are absent from `lnd_in`.\n\n## Also worth setting, unchanged by this branch\n\n`use_grainproduct = .true.`. It defaults to `.false.`, and when false\n`grainc_to_food` is routed into `litfall` (`CNVegCarbonFluxType:~4367`) — the\nharvested grain never leaves the domain and is eventually respired back, which\nbiases cropland NEE/NBP.\n\n## 7. Calendar-date manure application\n\n`manure_apply_month > 0` never worked: the gate sat inside the leaf-emergence\nonset block, which fires on a single timestep once per season, so a fixed\ncalendar date essentially never coincided with it and the manure was silently\nnever applied. Only `manure_apply_month = 0` was functional.\n\nThe date-driven case is now handled at the top of the crop patch loop, where it\nis reached every timestep, and the onset path is restricted to\n`manure_apply_month == 0` so the two cannot both fire. Only the organic C and N\nare date-driven; the ammoniacal fraction stays on the standard fertiliser\nschedule, metered from onset over `ndays_on`, since that is plant-available N.\nThe `manure_freq_years` gate now applies to the ammoniacal N on both paths.\n\nBecause the new block sits before the perennial branch, fruit-tree patches also\nreceive manure for the first time -- `FruitTreePhenology` writes no `fertC` /\n`fertN` of its own, so with `manure_apply_month = 0` perennials still get none.\n\n## Not addressed here\n\n* The single-timestep manure C pulse (`fertC = manureC / dtrad`) is kept, as\n  requested. It is numerically violent; if the balance check trips at a manure\n  application date, spreading it over `ndays_on` is the first thing to try.\n* In `CNNStateUpdate1Mod`, the perennial-woody branch skips\n  `livestemn_to_litter` while `CNPhenologyMod` may still route that flux into\n  the litter pools. If the N balance trips on fruit-tree patches, look there.\n'



def locate_root(start):
    """Walk up from `start` looking for the eCLM source tree."""
    d = os.path.abspath(start)
    while True:
        if os.path.isdir(os.path.join(d, "src", "clm5", "biogeochem")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def main():
    ap = argparse.ArgumentParser(description="Apply the eCLM_FYM correctness fixes in place.")
    ap.add_argument("--check", action="store_true",
                    help="report what would change, write nothing")
    ap.add_argument("--root", default=".",
                    help="path to the eCLM working tree (default: search upward from cwd)")
    ap.add_argument("--no-readme", action="store_true",
                    help="skip writing README_FYM_fixes.md")
    args = ap.parse_args()

    root = locate_root(args.root)
    if root is None:
        sys.exit("error: no eCLM tree found at or above %r "
                 "(expected src/clm5/biogeochem)" % os.path.abspath(args.root))
    print("eCLM tree: %s" % root)

    planned = {}       # path -> new content
    n_apply = n_done = 0
    failures = []

    for relpath, pairs in EDITS.items():
        full = os.path.join(root, relpath)
        if not os.path.isfile(full):
            failures.append("%s: file not found" % relpath)
            continue
        with open(full, encoding="utf-8") as fh:
            text = original = fh.read()

        applied = skipped = 0
        for idx, (old, new) in enumerate(pairs, 1):
            n_old = text.count(old)
            n_new = text.count(new)
            if n_old == 1:
                text = text.replace(old, new, 1)
                applied += 1
            elif n_old == 0 and n_new >= 1:
                skipped += 1          # already applied
            elif n_old > 1:
                failures.append("%s hunk %d: anchor is ambiguous (%d matches)"
                                % (relpath, idx, n_old))
            else:
                failures.append("%s hunk %d: anchor not found -- the file has "
                                "diverged from eCLM_FYM here" % (relpath, idx))

        n_apply += applied
        n_done += skipped
        status = "%2d applied" % applied
        if skipped:
            status += ", %d already applied" % skipped
        print("  %-50s %s" % (relpath, status))
        if text != original:
            planned[full] = text

    if failures:
        print("\nnothing written. %d problem(s):" % len(failures))
        for f in failures:
            print("  - %s" % f)
        sys.exit(1)

    if args.check:
        print("\n--check: %d edit(s) would be applied, %d already present. "
              "Nothing written." % (n_apply, n_done))
        return

    for full, text in planned.items():
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(text)

    if not args.no_readme:
        with open(os.path.join(root, "README_FYM_fixes.md"), "w", encoding="utf-8") as fh:
            fh.write(README)

    print("\n%d edit(s) applied across %d file(s); %d already present."
          % (n_apply, len(planned), n_done))
    if n_apply == 0:
        print("Tree was already up to date.")
        return
    print("""
Next:
  git diff                     # review
  cmake -S src -B bld -DCMAKE_BUILD_TYPE=RELEASE \\
        -DCMAKE_C_COMPILER=mpicc -DCMAKE_Fortran_COMPILER=mpifort
  cmake --build bld -j

New namelist variables, group &cfert_inparm (Fortran defaults apply if absent,
so the Python namelist generator needs no change):
  manure_nh4_frac   real  0.25   ammoniacal fraction of applied manure N
  cn_balance_tol_c  real  1e-7   C conservation abort threshold, gC/m2/timestep
  cn_balance_tol_n  real  1e-7   N conservation abort threshold, gN/m2/timestep

Also remember: use_grainproduct = .true., otherwise harvested grain C is routed
to litter and never leaves the domain, biasing cropland NEE/NBP.

Per-patch debug writes are now behind the compile-time parameter
debug_covercrop in clm_varctl.F90 (default .false.). Flip it and rebuild for
single-point debugging.""")


if __name__ == "__main__":
    main()
