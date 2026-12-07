"""Read only allowed event windows from the archived orbit 1a camera 4 CCD 3 bundle."""
import csv
import hashlib
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import requests
from astropy.io import fits
from astropy.wcs import WCS

out = Path(__file__).parent
cache = Path("data/ddt-recheck-tica")
frozen = json.loads(Path("results/followup-80387959-qlp90-100-20261009/frozen.json").read_text())
clock = frozen["best"]
duration = clock["duration"]
cycles = np.array([667, 668])
centers = clock["transit_time"] + cycles * clock["period"]
ra, dec = np.radians([165.3107, -48.6141])
direction = np.array([np.cos(ra)*np.cos(dec), np.sin(ra)*np.cos(dec), np.sin(dec)])
thread = threading.local()
bundle = "https://archive.stsci.edu/hlsps/tica/bundles/s0111/hlsp_tica_tess_ffi_s0111-o1a-cam4-ccd3_tess_v01_ffis.sh"
target_list = "https://tess.mit.edu/public/target_lists/2m/all_targets_S111_v1.csv"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_range(url, cadence, begin, end):
    name = f"{cadence}-{begin}-{end}.bin"
    path = cache / name
    if not path.exists():
        if not hasattr(thread, "http"):
            thread.http = requests.Session()
        for retry in range(6):
            try:
                r = thread.http.get(url, headers={"Range":f"bytes={begin}-{end}"}, timeout=65)
                r.raise_for_status()
                assert r.status_code == 206 and r.headers["Content-Range"].startswith(f"bytes {begin}-{end}/")
                assert len(r.content) == end - begin + 1
                tmp = path.with_suffix(".partial")
                tmp.write_bytes(r.content)
                tmp.replace(path)
                break
            except (requests.RequestException, AssertionError):
                if retry == 5:
                    raise
                time.sleep(2**retry)
    data = path.read_bytes()
    assert len(data) == end - begin + 1
    return data, {"range":[begin,end],"sha256":digest(data),"file":name}


def metadata(item):
    cadence, url = item
    raw, info = read_range(url, cadence, 0, 20159)
    pos = next(i for i in range(0, len(raw), 80) if raw[i:i+8] == b"END     ")
    padded = (pos//2880 + 1)*2880
    h = fits.Header.fromstring(raw[:pos+80].decode("ascii"), sep="")
    assert (h["CAMNUM"],h["CCDNUM"],h["CADENCE"],h["ORB_SEG"]) == (4,3,cadence,"o1a")
    assert h['BITPIX'] == -32 and h["SCIPIXS"] == "[45:2092,1:2048]"
    x,y = WCS(h).all_world2pix([[np.degrees(ra),np.degrees(dec)]],0)[0]
    t = h["MIDTJD"] + np.dot([h[f"TESS_{k}"] for k in "XYZ"],direction)/299792.458/86400
    return h, x, y, t, padded, info


def fetch(item):
    cadence,url = item
    h, x, y, t, padded, info = metadata(item)
    i = int(np.argmin(abs(t-centers)))
    row = dict(cadence=cadence, cycle=int(cycles[i]), btjd=t, offset=t-centers[i], x=x,y=y,
               midtjd=h["MIDTJD"],qual=h["QUAL_BIT"],fine=h["FINE"],coarse=h["COARSE"],
               dump=h["RW_DESAT"],stray=h["STRAYLT4"])
    entry = {"cadence":cadence,"url":url,"header":info}
    row["use"] = abs(row["offset"]) <= 3*duration and row["qual"] == 0 and row["fine"] and not any(row[k] for k in ["coarse","dump","stray"])
    if row["use"]:
        assert x0-7>=44 and x0+7<2092 and y0-7>=0 and y0+7<2048
        assert 44<=x<2092 and 0<=y<2048 and abs(x-x0)<1 and abs(y-y0)<1
        n=h["NAXIS1"]
        begin=padded+4*((y0-7)*n+x0-7)
        end=padded+4*((y0+7)*n+x0+8)-1
        data,entry["pixels"]=read_range(url,cadence,begin,end)
        buf=np.frombuffer(data,">f4")
        patch=np.stack([buf[k*n:k*n+15] for k in range(15)]).astype(float)
        dist=np.hypot(*np.mgrid[-7:8,-7:8])
        sky=np.median(patch[(dist>=5)&(dist<=7)])
        row["sky"]=sky
        for width in (3,5):
            d=width//2
            row[f"flux{width}"]=np.sum(patch[7-d:8+d,7-d:8+d]-sky)
        assert np.all(np.isfinite([sky,row["flux3"],row["flux5"]]))
    return entry,row


if __name__ == "__main__":
    src=(cache/"list.txt").read_text()
    urls=re.findall(r"'(https://[^']+)'",src)
    items=[(int(re.search(r'o1-(\d+)-cam',url)[1]),url) for url in urls]
    assert len(items)==len(set(items))==2945
    first,x,y,_,_,first_record=metadata(items[0])
    last,_,_,_,_,last_record=metadata(items[-1])
    x0,y0=map(lambda v:int(np.rint(v)),(x,y))
    subset=[item for item in items if np.min(abs(first["MIDTJD"]+(item[0]-items[0][0])*200/86400-centers)) < 3*duration+.013]
    print(f"Retrieving {len(subset)} frame windows; anchor {x0},{y0}",flush=True)
    with ThreadPoolExecutor(max_workers=16) as pool:
        measurements=list(pool.map(fetch,subset))
    manifest={"bundle":{"url":bundle,"sha256":digest((cache/"list.txt").read_bytes())},
              "target_list":{"url":target_list,"sha256":digest((cache/"target-list.csv").read_bytes())},
              "first":{"url":items[0][1],"begin_tjd":first["STARTTJD"],"header":first_record},
              "last":{"url":items[-1][1],"end_tjd":last["ENDTJD"],"header":last_record},
              "n_bundle":len(items),"anchor_zero_based":[x0,y0],"first_target_xy":[x,y],
              "windows":[e for e,r in measurements]}
    (out/"manifest.json").write_text(json.dumps(manifest,indent=1)+"\n")
    with (out/"photometry.csv").open("w") as f:
        w=csv.DictWriter(f,fieldnames=list(measurements[0][1])+["sky","flux3","flux5"])
        w.writeheader()
        w.writerows(r for e,r in measurements)
