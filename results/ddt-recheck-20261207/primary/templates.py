"""Refit the empirical source models with the original grid data using previously restored pixels."""
from pathlib import Path
import os
import shutil
import numpy as np
from replay import ROOT, WORK, digest, read, replay_script, save
group="prf-80387959-20261009"
original=ROOT/"results"/group
dest=WORK/"results"/group
shutil.copytree(original,dest,dirs_exist_ok=True)
for target,source in [(WORK/"data/prf",ROOT/"data/prf"),(WORK/"src",ROOT/"src")]:
    if not target.exists():
        target.symlink_to(source)
inputs={model["path"]:model["source"] for sector in read(original/"models.json")["sectors"] for model in sector["models"]}
for name,meta in inputs.items():
    assert digest(ROOT/name)==meta["sha256"]
replay_script(group,"validate_mission.py")
replay_script(group,"analyze.py")
replay_script(group,"controls.py")
fits=read(dest/"fits.json")["sectors"]
controls=read(dest/"empirical-controls.json")["sectors"]
rows=[]
for row,old,ctrl,cold in zip(fits,read(original/"fits.json")["sectors"],controls,read(original/"empirical-controls.json")["sectors"],strict=True):
    def winner(r):
        return min(r["hypotheses"],key=lambda v:v["chi2"])["tic"]
    assert winner(row)==winner(old)
    worst=max(abs(a["chi2"]-b["chi2"]) for a,b in zip(row["hypotheses"],old["hypotheses"],strict=True))
    assert worst<0.01
    assert ctrl["correct_host"]==cold["correct_host"]
    injected_matches=0
    for a,b in zip(ctrl["controls"],cold["controls"],strict=True):
        for ia,ib in zip(a["injections"],b["injections"],strict=True):
            assert ia["winner"]==ib["winner"]
            injected_matches+=1
    rows.append(dict(sector=row["sector"],winner=winner(row),maximum_chi2_difference=worst,verified_control_injections=injected_matches,target_correct=ctrl["correct_host"]["80387959"],controls=ctrl["n_controls"]))
save("templates.json",dict(mission_grid_files_verified=len(inputs),mission_position_tests=len(read(dest/"mission-injection-validation.json")),sectors=rows))
