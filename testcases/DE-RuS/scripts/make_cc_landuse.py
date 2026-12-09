"""
make_cc_landuse.py -- rotation file with winter cover crops for the Selhausen
test case, built from the realistic DE-RuS rotation file.

The main-crop sequence (PCT_CFT, one crop per year) is copied unchanged. A
cover crop is added in PCT_CFT_WINTER of year N when the main crop of year
N+1 is spring-sown (min_NH_planting_date < 0700 in the parameter file), i.e.
the field would otherwise lie bare over winter. Years followed by an
autumn-sown crop, and the last year, get no cover crop.

Layout: one slot per crop PFT of the 81-PFT parameter file, i.e. 66 slots
(slot k = PFT 14 + k). The source file may have 64 or 66 slots; PCT_CFT is
copied into the first 64 and the cover crop (covercrop_1, PFT 79) goes into
slot 65. Tropical soybean (slots 63/64) can therefore be a rotation crop.

Run in Jupyter:  %run /p/project1/cjicg41/jicg4180/eCLM_FYM_testcase/scripts/make_cc_landuse.py
"""
import os
os.environ["HDF5_USE_FILE_LOCKING"] = "FALSE"
import numpy as np
import netCDF4 as nc

# ----------------------------------------------------------------- settings
TESTDIR   = "/p/project1/cjicg41/jicg4180/eCLM_FYM_testcase"
SRC       = f"{TESTDIR}/inputs/derus_rotation_landuse.nc"          # realistic rotation, no cover crop
PARAMFILE = f"{TESTDIR}/inputs/clm5_params_rotation_SBtuned_WBfromWW_CCtuned_v1_WBww_cc81.nc"
OUT       = f"{TESTDIR}/inputs/derus_rotation_cc_landuse.nc"
CC_NAME   = "covercrop_1"   # cover crop written into PCT_CFT_WINTER
OVERWRITE = False


def names(path):
    with nc.Dataset(path) as d:
        return [r.tobytes().decode("ascii", "ignore").strip("\x00 ").strip()
                for r in np.asarray(d["pftname"][:])]


if os.path.exists(OUT) and not OVERWRITE:
    raise SystemExit(f"{OUT} exists; remove it or set OVERWRITE = True")

pn = names(PARAMFILE)
if len(pn) != 81 or pn[79:81] != ["covercrop_1", "covercrop_2"]:
    raise SystemExit(f"PARAMFILE must be the 81-PFT file with covercrop_1/2 at 79/80 ({len(pn)} PFTs)")
with nc.Dataset(PARAMFILE) as p:
    plant = np.asarray(p["min_NH_planting_date"][:], dtype=float)
CFT_LB = 15
N_OUT = len(pn) - CFT_LB                 # 66 slots: PFTs 15..80
CC_PFT = pn.index(CC_NAME)               # 79
cc_plant = plant[CC_PFT]

with nc.Dataset(SRC) as s:
    years = np.asarray(s["YEAR"][:]).astype(int)
    src = np.ma.filled(np.asarray(s["PCT_CFT"][:], dtype=float), 0.0)   # (time, cft, lndgrid)
    cft_lb = int(getattr(s, "cft_lb", CFT_LB))
    n_src = src.shape[1]
    if cft_lb != CFT_LB or n_src not in (64, N_OUT):
        raise SystemExit(f"expected 64 or {N_OUT} slots from PFT {CFT_LB}, file has {n_src} from {cft_lb}")
    pct = np.zeros((src.shape[0], N_OUT, src.shape[2]))
    pct[:, :n_src, :] = src
    if n_src == 64 and pct[:, 62:64, :].any():
        print("note: source slots 63/64 are not empty; in a 64-slot file they meant cover crops, "
              "here they are kept as tropical soybean")

    main = pct.sum(axis=2).argmax(axis=1) + cft_lb                     # dominant main crop per year
    winter = np.zeros_like(pct)
    print(f"{'year':>5} {'main crop':26s} {'next year':26s} cover crop")
    for t, y in enumerate(years):
        nxt = main[t + 1] if t + 1 < len(years) else None
        spring_next = nxt is not None and plant[nxt] < 700
        if spring_next:
            winter[t, CC_PFT - cft_lb, :] = 100.0
        print(f"{y:5d} {pn[main[t]]:26s} {pn[nxt] if nxt is not None else '-':26s} "
              f"{'covercrop_1 (sown ' + str(int(cc_plant)) + ')' if spring_next else '-'}")

    with nc.Dataset(OUT, "w", format=s.file_format) as o:
        o.setncatts({a: s.getncattr(a) for a in s.ncattrs()})
        o.cft_lb = np.int32(cft_lb)
        o.history = (f"make_cc_landuse.py: {N_OUT} slots; PCT_CFT from {SRC}; PCT_CFT_WINTER = "
                     f"{CC_NAME} (slot {CC_PFT - cft_lb + 1}) before spring-sown main crops. "
                     + str(getattr(s, "history", "")))
        for d, dim in s.dimensions.items():
            o.createDimension(d, None if dim.isunlimited() else (N_OUT if d == "cft" else len(dim)))
        for name, v in s.variables.items():
            if name == "PCT_CFT_WINTER":
                continue
            if name == "PCT_CFT":
                ov = o.createVariable(name, "f8", v.dimensions)
                ov.setncatts({a: v.getncattr(a) for a in v.ncattrs() if a != "_FillValue"})
                ov[:] = pct
                continue
            fill = v.getncattr("_FillValue") if "_FillValue" in v.ncattrs() else None
            ov = o.createVariable(name, v.dtype, v.dimensions, fill_value=fill)
            ov.setncatts({a: v.getncattr(a) for a in v.ncattrs() if a != "_FillValue"})
            ov[:] = v[:]
        w = o.createVariable("PCT_CFT_WINTER", "f8", s["PCT_CFT"].dimensions)
        w.long_name = "winter cover crop, percent of crop landunit (slot k = PFT 14 + k)"
        w.units = "%"
        w[:] = winter

print(f"\nwrote {OUT}: {int((winter.sum(axis=(1, 2)) > 0).sum())} of {len(years)} years with a cover crop")
