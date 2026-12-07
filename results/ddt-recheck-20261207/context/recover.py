"""Restore only prior inspected products with a saved archive URL and exact SHA-256."""
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
import tempfile
import urllib.request

cache = Path("data/ddt-recheck-context")
mirror = cache / "mirror"
out = Path(__file__).resolve().parent
manifest = json.loads(Path("paper/evidence-manifest.json").read_text())
dirs = {Path(r["path"]).parent for r in manifest["source_records"] if r["path"].startswith("results/")}
ledger = out / "replays.json"
replays = json.loads(ledger.read_text()) if ledger.exists() else []
dirs.update(Path(r["program"]).parent for r in replays if not r["passed"])
paths = set()
for row in replays:
    paths.update(re.findall(r"'(data/[^']+?\.fits)'",row["detail"]))
    match = re.search(r"hlsp_tess-spoc_tess_phot_0*(\d+)-s(\d+)_tess_v1_lc",row["detail"])
    if match:
        tic,sector=match.groups()
        paths.add(f"data/lightcurves/s{sector}-{tic}.fits")
    qlp = re.search(r"hlsp_qlp_tess_ffi_s(\d+)-0*(\d+)_tess",row["detail"])
    if qlp:
        sector,tic=qlp.groups()
        paths.add(f"data/qlp/{tic}-s{sector}.fits")
for d in dirs:
    for p in d.glob("*.json"):
        if p.stat().st_size < 10_000_000:
            paths.update(re.findall(r'"(data/[^"\\]+?\.fits)"', p.read_text()))
for folder in ("solar-radius-positive-controls-20261011","solar-radius-shallow-injections-20261011"):
    for row in json.loads((Path("results")/folder/"selected.json").read_text()):
        t=row.get("target",row)
        paths.update(f"data/lightcurves/s{sec:04d}-{t['tic']}.fits" for sec in t["training_sectors"])
for name in ("lightcurves","qlp","pixels"):
    dest=mirror/name
    if not dest.exists():
        dest.parent.mkdir(parents=True,exist_ok=True)
        subprocess.run(["cp","-al",str(Path("data")/name),str(dest)],check=True)
# Include previous verified downloads in the final provenance ledger.
for name in ("lightcurves", "qlp", "pixels"):
    paths.update(f"data/{name}/{p.name}" for p in (mirror/name).glob("*.fits"))
def recover(s):
    p = Path(s)
    if len(p.parts)!=3 or p.parts[1] not in {"qlp","lightcurves","pixels"}:
        return None
    sidecar = Path(s+".json")
    if not sidecar.is_file():
        return None
    meta = json.loads(sidecar.read_text())
    url, expected = meta.get("url",""),meta.get("sha256","")
    if not re.fullmatch("[a-f0-9]{64}",expected) or not url.startswith(("https://mast.stsci.edu/","https://archive.stsci.edu/")):
        return None
    target = mirror / p.relative_to("data")
    record = dict(path=s, url=url,sha256=expected)
    for source in (target,Path("data/ddt-recheck-primary")/p,Path("data/ddt-recheck-secondary")/p):
        if source.is_file() and hashlib.file_digest(source.open("rb"),"sha256").hexdigest()==expected:
            if not target.exists(): os.link(source,target)
            return dict(**record,status="verified cached bytes")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url,timeout=60) as r: raw = r.read()
            if hashlib.sha256(raw).hexdigest()!=expected: raise ValueError("archive hash differs")
            with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as staged:
                staged.write(raw)
            os.replace(staged.name, target)
            return dict(**record,status="retrieved exact bytes")
        except Exception as exc:
            error=str(exc)
            time.sleep(attempt+1)
    return dict(**record,status=error)
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
    rows=[r for r in pool.map(recover,sorted(paths)) if r]
(out/"restored.json").write_text(json.dumps(rows,indent=2)+"\n")
print(len(rows),"recorded")
