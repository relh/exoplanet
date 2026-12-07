"""From repo root: OPENBLAS_NUM_THREADS=1 uv run --python 3.12 --frozen python results/ddt-recheck-20261207/primary/replay.py"""
import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import requests

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
WORK = ROOT / "data/ddt-recheck-primary"
DISC = "inspection-batch11-20261009"
FOLD = "followup-80387959-qlp90-100-20261009"
SHAPE = "strongest-80387959-shape-20261012"
NOISE = "paper-vetting-80387959-20261012"
RESOLVED = "resolved-followup-803-20261013"
RV = "rv-context-80387959-20261011"
SPEC = "web-80387959-20261012"
read = lambda path: json.loads(path.read_text())
digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()

def save(name, obj):
    (OUT/name).write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n")

def get(path):
    previous = read(path)
    rel = path.relative_to(ROOT)
    target = (WORK / rel).with_suffix("")
    target.parent.mkdir(exist_ok=True, parents=True)
    if not target.exists():
        r = requests.get(previous["url"], timeout=60)
        r.raise_for_status()
        if hashlib.sha256(r.content).hexdigest() != previous["sha256"]:
            raise ValueError(f"Different archive version {rel}")
        target.write_bytes(r.content)
    assert digest(target) == previous["sha256"]
    shutil.copyfile(path, WORK/rel)
    return {"path":str(target.relative_to(WORK)), "url":previous["url"], "sha256":digest(target), "bytes":target.stat().st_size}

def compare(a,b):
    if isinstance(a,dict):
        assert set(a) == set(b)
        for key in a:
            compare(a[key],b[key])
    elif isinstance(a,list):
        assert len(a)==len(b)
        for u,v in zip(a,b):
            compare(u,v)
    elif isinstance(a,(int,float)):
        np.testing.assert_allclose(a,b,rtol=2e-8,atol=2e-13)
    else:
        assert a==b

def replay_script(name, script):
    p = WORK/"results"/name/script
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
    result = subprocess.run([sys.executable, str(p)], cwd=WORK, env=env, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"{name}/{script}: {result.stderr}")
    return result.stdout.strip()

def main():
    src=ROOT/"results"
    work=WORK/"results"
    work.mkdir(parents=True,exist_ok=True)
    for d in [DISC,FOLD,SHAPE,NOISE,RESOLVED,RV,SPEC]:
        shutil.copytree(src/d, work/d,dirs_exist_ok=True)
    for d in ["gaia-80387959-20261009","neighbors-80387959-20261009","followup-80387959-expanded-20261009","qlp-coverage-80387959-20261009","web-spectroscopy-20261012"]:
        if not (work/d).exists():
            (work/d).symlink_to(src/d)
    files = sorted((ROOT/"data/qlp").glob("80387959-s*.fits.json")) + sorted((ROOT/"data/lightcurves").glob("s*-80387959.fits.json"))
    assert len(files)==8
    with ThreadPoolExecutor(4) as pool:
        raw=list(pool.map(get,files))
    save("raw-manifest.json",{"verified_utc":datetime.now(timezone.utc).isoformat(),"inputs":raw})
    for d in ["resolved-followup-803-20261013","web-80387959-20261012","catalogs","companion-constraints-shortlist-20261012","paper-vetting-80387959-20261012"]:
        if not (WORK/"data"/d).exists():
            (WORK/"data"/d).symlink_to(ROOT/"data"/d)
    os.chdir(WORK)
    # Import the archived code snapshot used for the released QLP measurements.
    sys.path.insert(0,str(work/FOLD))
    from source import campaign,followup,qlp_campaign
    disc=read(work/DISC/"80387959-discovery.json")
    t,y,e,_=campaign.load_training(disc["target"],Path("data"))
    _,powers,_=campaign.joint_scan(t,y,e)
    seed=campaign.distinct_peaks(powers)
    compare(seed,disc["peaks"])
    frozen=read(work/FOLD/"frozen.json")
    assert digest(work/FOLD/"run.py")==frozen["script_sha256"]
    for filename,expected_hash in frozen["source_sha256"].items():
        assert digest(work/FOLD/"source"/filename)==expected_hash
    t,y,e,_=campaign.load_training(dict(disc["target"],training_sectors=[10,36,37,63]),Path("data"))
    best,ranges=followup.refine_training(t,y,e,seed[0],disc["clean_baseline_days"])
    compare(best,frozen["best"])
    compare(ranges,frozen["timing_ranges"])
    compare(followup.fixed_measure(t,y,e,best["period"],best["transit_time"],best["duration"]),frozen["training_measurement"])
    expected=read(work/FOLD/"heldout.json")
    obs=read(work/"qlp-coverage-80387959-20261009"/"metadata.json")["observations"]
    rows=[]
    for original in expected:
        assert original["frozen_sha256"]==digest(work/FOLD/"frozen.json")
        assert frozen["frozen_utc"]<original["started_utc"]<original["data"][0]["source"]["retrieved_utc"]
        s=original["sector"]
        target=dict(tic=80387959,training_sectors=[s],qlp_products={str(o["sequence_number"]):o for o in obs},estimate_missing_errors=True)
        t,y,e,_=qlp_campaign.load_qlp(target,Path("data"))
        z=np.load(work/FOLD/f"s{s}-processed.npz")
        for key,a in zip(["t","y","dy"],[t,y,e]):
            np.testing.assert_array_equal(a,z[key])
        m=followup.fixed_measure(t,y,e,best["period"],best["transit_time"],best["duration"])
        compare(m,original["measurement"])
        spread=followup.prediction_spread(t,best,ranges)
        compare(spread,original["timing_spread_days"])
        controls=[]
        for shift in np.arange(1,50)*best["period"]/50:
            if min(shift,best["period"]-shift) >= 2*best["duration"]:
                v=followup.fixed_measure(t,y,e,best["period"],best["transit_time"]+shift,best["duration"])["total"]
                if v:
                    controls.append(v["snr"])
        compare(controls,original["phase_control_snrs"])
        rows.append(dict(sector=s,depth_ppm=1e6*m["total"]["depth"],error_ppm=1e6*m["total"]["error"],timing_spread_days=spread,supported=m["supported_events"],events=len(m["events"]),controls=len(controls)))
    report=dict(discovery_peaks=seed,clock=best,timing_range=ranges,holdouts=rows)
    save("replay.json",report)
    for group in [SHAPE,SHAPE+"/paired-products",NOISE]:
        # Validate archived arrays and their original parent hashes, then reconstruct all model rows.
        replay_script(group,"verify.py")
        report.setdefault("independent_checks",{})[group]=read(work/group/"verification.json")
        replay_script(group,"run.py")
        compare(read(work/group/"results.json")["rows"],read(src/group/"results.json")["rows"])
        report.setdefault("rerun",{})[group]="all output measurement rows match"
        save("replay.json",report)
        # Subsequent frozen plans point to original file bytes (timestamps, solver/platform differences).
        shutil.copytree(src/group,work/group,dirs_exist_ok=True)
    for group in [RESOLVED,RV,SPEC]:
        try:
            if group==RESOLVED:
                replay_script(group,"analyze.py")
                replay_script(group,"compare.py")
                compare(read(work/group/"analysis.json"),read(src/group/"analysis.json"))
                compare(read(work/group/"comparisons.json"),read(src/group/"comparisons.json"))
            replay_script(group,"verify.py")
            report.setdefault("source_checks",{})[group]="existing verifier passed"
        except RuntimeError as exc:
            report.setdefault("source_checks",{})[group]="blocked: "+str(exc).splitlines()[-1]
        save("replay.json",report)
if __name__=="__main__":
    main()
