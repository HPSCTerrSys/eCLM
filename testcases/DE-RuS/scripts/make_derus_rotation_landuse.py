"""
make_derus_rotation_landuse.py -- rotation file of the Selhausen (DE-RuS) test
case, written directly from the crop sequence below (main crop and winter
cover crop per year).

Year N is the crop HARVESTED in year N: a winter cereal entered for 2012 is
sown in autumn 2011. The winter entry of year N is the cover crop sown in
autumn of year N and terminated on 31 March of year N+1.

Crop names are looked up in `pftname` of the parameter file, never as
hardcoded indices. With the 81-PFT file the file gets 66 slots
(slot k = PFT 14 + k; 63/64 tropical soybean, 65/66 covercrop_1/covercrop_2).
The parameter file must be the one the case uses as paramfile and
covercrop_paramfile.

Run in Jupyter:  %run /p/project1/cjicg41/jicg4180/eCLM_FYM_testcase/scripts/make_derus_rotation_landuse.py
"""
import os
import glob
os.environ["HDF5_USE_FILE_LOCKING"] = "FALSE"
import numpy as np
import netCDF4 as nc

# ----------------------------------------------------------------- settings
TESTDIR   = "/p/project1/cjicg41/jicg4180/eCLM_FYM_testcase"
PARAMFILE = f"{TESTDIR}/inputs/clm5_params_rotation_SBtuned_WBfromWW_CCtuned_v1_WBww_cc81.nc"
OUT       = f"{TESTDIR}/inputs/derus_rotation_cc_landuse.nc"
OVERWRITE = False

# DE-RuS crop sequence: (year, main crop harvested that year, cover crop sown that autumn or None)
ROTATION = [
    (2011, "sugarbeet",     None),
    (2012, "winter_wheat",  None),
    (2013, "winter_wheat",  "covercrop_1"),
    (2014, "sugarbeet",     None),
    (2015, "winter_wheat",  None),
    (2016, "winter_barley", "covercrop_1"),
    (2017, "sugarbeet",     None),
    (2018, "winter_wheat",  "covercrop_1"),
    (2019, "potatoes",      None),
]

# ----------------------------------------------------------------- build
CFT_LB = 15                                            # first crop PFT

if os.path.exists(OUT) and not OVERWRITE:
    raise SystemExit(f"{OUT} exists; remove it or set OVERWRITE = True")

with nc.Dataset(PARAMFILE) as p:
    pn = [r.tobytes().decode("ascii", "ignore").strip("\x00 ").strip() for r in np.asarray(p["pftname"][:])]
    plant = np.asarray(p["min_NH_planting_date"][:], dtype=float)
n_cft = len(pn) - CFT_LB                               # 66 with the 81-PFT file

# coordinates from the domain file of the test case
dom = glob.glob(f"{TESTDIR}/inputs/domain*.nc")
if len(dom) != 1:
    raise SystemExit(f"expected one domain*.nc in {TESTDIR}/inputs, found {dom}")
with nc.Dataset(dom[0]) as d:
    lon = np.asarray(d["xc"][:]).ravel()
    lat = np.asarray(d["yc"][:]).ravel()

years = [r[0] for r in ROTATION]
if len(set(years)) != len(years) or years != sorted(years):
    raise SystemExit("ROTATION needs one entry per year, in ascending order")

def slot(name):
    if name not in pn:
        raise SystemExit(f"'{name}' is not a pftname in {os.path.basename(PARAMFILE)}")
    i = pn.index(name)
    if i < CFT_LB:
        raise SystemExit(f"'{name}' (PFT {i}) is not a crop")
    return i - CFT_LB

main = np.zeros((len(years), n_cft, lon.size))
winter = np.zeros_like(main)
print(f"{'year':>5} {'main crop':16} {'sown':>5}   cover crop (autumn)")
for t, (y, crop, cc) in enumerate(ROTATION):
    main[t, slot(crop), :] = 100.0
    if cc:
        winter[t, slot(cc), :] = 100.0
    print(f"{y:5d} {crop:16} {'autumn' if plant[pn.index(crop)] > 700 else 'spring':>6}   {cc or '-'}")

with nc.Dataset(OUT, "w", format="NETCDF4_CLASSIC") as o:
    o.createDimension("time", None)
    o.createDimension("cft", n_cft)
    o.createDimension("lndgrid", lon.size)
    o.cft_lb = np.int32(CFT_LB)
    o.history = (f"make_derus_rotation_landuse.py: DE-RuS rotation {years[0]}-{years[-1]}, "
                 f"{n_cft} slots (slot k = PFT {CFT_LB - 1} + k), names from {os.path.basename(PARAMFILE)}")
    v = o.createVariable("YEAR", "i4", ("time",)); v[:] = years
    v = o.createVariable("LONGXY", "f8", ("lndgrid",)); v[:] = lon; v.units = "degrees_east"
    v = o.createVariable("LATIXY", "f8", ("lndgrid",)); v[:] = lat; v.units = "degrees_north"
    v = o.createVariable("PCT_CFT", "f8", ("time", "cft", "lndgrid")); v[:] = main
    v.long_name = "main crop, percent of crop landunit"; v.units = "%"
    v = o.createVariable("PCT_CFT_WINTER", "f8", ("time", "cft", "lndgrid")); v[:] = winter
    v.long_name = "winter cover crop sown in autumn of YEAR, percent of crop landunit"; v.units = "%"

print(f"\nwrote {OUT}: {len(years)} years, {n_cft} slots, "
      f"{int((winter.sum(axis=(1, 2)) > 0).sum())} winters with a cover crop")
