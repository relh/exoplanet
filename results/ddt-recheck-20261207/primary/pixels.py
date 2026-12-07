"""Rebuild fixed-host fits from historical science pixels; verify archived subimages before reuse."""
from pathlib import Path
import io
import os
import shutil
import zipfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import requests
from astropy.coordinates import SkyCoord
from astropy.io import fits
from astropy import units as u
from exoplanet.pixel_vet import difference_events
from exoplanet.prf_fit import fit_templates

from replay import ROOT, WORK, FOLD, digest, read, save, get, compare

BASE = ROOT/"results/prf-80387959-20261009"
META = read(BASE/"models.json")["sectors"]
PIXELS = WORK/"data/pixels"

def get_pixels(m):
    s=m["sector"]
    path=WORK/m["pixel_path"]
    if s <= 63:
        return get(ROOT/(m["pixel_path"]+".json"))
    query=read(ROOT/f"results/tesscut-80387959-s{s}-20261009/request.json")["params"]
    base="https://mast.stsci.edu/tesscut/api/v0.1/astrocut"
    req=requests.Request("GET",base,params=query).prepare()
    if not path.exists():
        res=requests.get(req.url,timeout=(15,160))
        res.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(res.content)) as bundle:
            path.write_bytes(bundle.read(path.name))
    return dict(path=str(path.relative_to(WORK)), url=req.url, sha256=digest(path), original_sha256=m["pixel_sha256"], original_bytes=(digest(path)==m["pixel_sha256"]),bytes=path.stat().st_size)

def measure(m, clock):
    sector=m["sector"]
    reference=read(ROOT/"results/prf-80387959-event-stability-20261011/results.json")
    orig=next(r for r in reference if r["sector"]==sector)
    z=np.load(BASE/f"s{sector}-images.npz")
    models={k.removeprefix("template_"):z[k] for k in z.files if k.startswith("template_")}
    saved=z["difference"],z["error"]
    with fits.open(WORK/m["pixel_path"]) as hd:
        d=hd[1].data
        good=np.isfinite(d["TIME"])
        t,q,flux,err=[d[k][good].astype(float) for k in ["TIME","QUALITY","FLUX","FLUX_ERR"]]
    diff,sigma,images,nums=difference_events(t,flux,err,q,clock)
    for real,archive in zip((diff,sigma),saved):
        np.testing.assert_allclose(real,archive,rtol=1e-10,atol=1e-10)
    def fitted(im,err):
        fits={key:fit_templates(im,err,[model]) for key,model in models.items()}
        chi={key:r["chi2"] for key,r in fits.items()}
        return dict(winner=min(chi,key=chi.get),chi2=chi,amplitudes={key:float(r["coefficients"][0]) for key,r in fits.items()},target_delta_chi2=chi["80387959"]-min(chi.values()))
    full=fitted(diff,sigma)
    compare(full,orig["full"])
    phase=(t-clock["transit_time"]+clock["period"]/2)%clock["period"]-clock["period"]/2
    e=np.rint((t-clock["transit_time"])/clock["period"]).astype(int)
    variance=[]
    for n in nums:
        inside=(e==n)&(q==0)&(abs(phase)<clock["duration"]/2)
        outside=(e==n)&(q==0)&(abs(phase)>clock["duration"])&(abs(phase)<3*clock["duration"])
        variance.append(sum(np.nansum(err[sel]**2,axis=0)/sel.sum()**2 for sel in [inside,outside]))
    variance=np.array(variance)
    for i,n in enumerate(nums):
        compare(dict(event=int(n),**fitted(images[i],np.sqrt(variance[i]))),orig["individual"][i])
        keep=np.arange(len(nums))!=i
        w=np.divide(1,variance[keep],out=np.zeros_like(variance[keep]),where=variance[keep]>0)
        total=w.sum(axis=0)
        combined=np.divide((w*images[keep]).sum(axis=0),total,out=np.zeros_like(total),where=total>0)
        noise=np.sqrt(np.divide(1,total,out=np.full_like(total,np.inf),where=total>0))
        compare(dict(omitted_event=int(n),n_remaining=int(keep.sum()),**fitted(combined,noise)),orig["leave_one_out"][i])
    return dict(sector=sector,events=len(nums),full_winner=full["winner"],omission_winners=orig["leave_one_out_winners"],verified="raw pixel stack, per-event and omission images refitted against archived mission PRF templates")

if __name__=="__main__":
    PIXELS.mkdir(parents=True,exist_ok=True)
    clock=read(ROOT/"results"/FOLD/"frozen.json")["best"]
    near=read(ROOT/"results/neighbors-80387959-20261009/tic-neighbors.json")
    coords=[SkyCoord(*[(next(r for r in near if r["ID"]==n))[k]*u.deg for k in ["ra","dec"]]) for n in (80387959,80387965)]
    r=dict(separation_arcsec=coords[0].separation(coords[1]).arcsec,raw=[],remeasured=[])
    with ThreadPoolExecutor(5) as p:
        jobs=[p.submit(get_pixels,m) for m in META]
        for m,job in zip(META,jobs):
            try:
                r["raw"].append(job.result())
                r["remeasured"].append(measure(m,clock))
            except Exception as exc:
                r.setdefault("failed",[]).append(dict(sector=m["sector"],error=repr(exc)))
            save("pixels.json",r)
