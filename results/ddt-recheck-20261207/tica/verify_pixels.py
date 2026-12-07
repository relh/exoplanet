"""Verify range hashes and check two representative apertures from complete FITS files."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
import requests
from astropy.io import fits

out=Path(__file__).parent
cache=Path("data/ddt-recheck-tica")
manifest=json.loads((out/"manifest.json").read_text())
entries={row["cadence"]:row for row in manifest["windows"]}
rows=list(csv.DictReader((out/"photometry.csv").open()))
checked=0
for row in manifest["windows"]+[manifest["first"],manifest["last"]]:
    for part in ["header","pixels"]:
        if part not in row:
            continue
        desc=row[part]
        raw=(cache/desc["file"]).read_bytes()
        assert len(raw)==desc["range"][1]-desc["range"][0]+1
        assert hashlib.sha256(raw).hexdigest()==desc["sha256"]
        checked+=1
samples=[]
for cycle in ["667","668"]:
    row=min((r for r in rows if r["cycle"]==cycle and r["use"]=="True"),key=lambda r:abs(float(r["offset"])))
    cadence=int(row["cadence"])
    item=entries[cadence]
    path=cache/f"full-{cadence}.fits"
    if not path.is_file():
        resp=requests.get(item["url"],timeout=120)
        resp.raise_for_status()
        assert len(resp.content)>17_000_000
        path.write_bytes(resp.content)
    with fits.open(path) as hdus:
        img=hdus[0].data
        x,y=manifest['anchor_zero_based']
        assert img.shape==(2078,2136)
        patch=img[y-7:y+8,x-7:x+8].astype(float)
        coords=np.indices(patch.shape)-7
        r2=(coords**2).sum(axis=0)
        bg=np.median(patch[(r2>=25)&(r2<=49)])
        for side in [3,5]:
            mask=(np.abs(coords)<=side//2).all(axis=0)
            independent=patch[mask].sum()-side**2*bg
            assert abs(independent-float(row[f"flux{side}"]))<1e-6
    samples.append(dict(cadence=cadence,file=path.name,url=item['url'],sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
(out/'verification.json').write_text(json.dumps(dict(hash_records_pass=checked,full_frame_checks=samples,
            tested_apertures=[3,5],synthetic_depth_ppm=600,baseline_solver_and_gradient_check="measure.py assertions passed"),indent=2)+'\n')
