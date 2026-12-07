"""Replay both targets' aperture/dilution budget after the primary and secondary data restores."""
import shutil
from pathlib import Path
from replay import ROOT, WORK, read, compare, replay_script, save
group="paper-host-vetting-20261012"
orig=ROOT/"results"/group
dest=WORK/"results"/group
shutil.copytree(orig,dest,dirs_exist_ok=True)
plan=read(orig/"plan.json")
for p in map(Path,plan["inputs"]):
    target=WORK/p
    if not target.exists():
        donor=ROOT/p
        if not donor.exists():
            donor=ROOT/"data/ddt-recheck-secondary"/p
        assert donor.is_file(),p
        target.parent.mkdir(parents=True,exist_ok=True)
        target.symlink_to(donor)
replay_script(group,"run.py")
for key in ["measurements","neighbors"]:
    compare(read(dest/"results.json")[key],read(orig/"results.json")[key])
replay_script(group,"verify.py")
res=read(dest/"results.json")
near=[r for r in res["neighbors"] if r["tic"]==80387959 and r["neighbor"]==80387965]
save("host-budget.json",dict(verification=read(dest/"verification.json"),neighbor_equal_throughput_eclipse_percent=[100*r["equal_throughput_eclipse_fraction"] for r in near],neighbor_separation_arcsec=near[0]["separation_arcsec"]))
