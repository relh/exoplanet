"""Replay the downstream S63/S90 contamination controls with the 2026-12 reconstructed cutout."""
import json
import os
import shutil
import tempfile
from pathlib import Path
from replay import ROOT, WORK, OUT, digest, read, compare, save, RESOLVED
import subprocess, sys

root=Path(tempfile.mkdtemp(dir=WORK,prefix="pixel-controls-"))
(root/"data").symlink_to(WORK/"data")
(root/"src").symlink_to(ROOT/"src")
(root/"results").mkdir()
for group in ["followup-80387959-qlp90-100-20261009","prf-80387959-event-stability-20261011"]:
    (root/"results"/group).symlink_to(ROOT/"results"/group)
base="prf-80387959-20261009"
shutil.copytree(ROOT/"results"/base,root/"results"/base)
manifest=root/"results"/base/"models.json"
geometry=read(manifest)
for m in geometry["sectors"]:
    m["pixel_sha256"]=digest(root/m["pixel_path"])
manifest.write_text(json.dumps(geometry))
report={"cutout_amendment":"Only the scratch model manifest uses regenerated cutout container hashes from pixels.json. All archived templates and original clocks are retained."}
for group in ["prf-80387959-event-controls-20261011","prf-80387959-motion-sensitivity-20261011"]:
    original=ROOT/"results"/group
    output=root/"results"/group
    output.mkdir()
    shutil.copyfile(original/"run.py",output/"run.py")
    subprocess.run([sys.executable,str(output/"run.py")],cwd=root,check=True,stdout=subprocess.DEVNULL)
    reproduced=read(output/"results.json")
    archived=read(original/"results.json")
    for new,old in zip(reproduced,archived,strict=True):
        compare({k:v for k,v in new.items() if k!="pixel_sha256"},{k:v for k,v in old.items() if k!="pixel_sha256"})
    report[group]=dict(events=len(reproduced),matched_windows=sum(r["n_controls"] for r in reproduced),status="all event, artifact and injected-control measurements agree")
save("controls.json",report)
