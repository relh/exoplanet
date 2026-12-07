"""Recheck schedule + detector placement from the published boresights."""
import csv
import hashlib
import html
import io
import json
import re
from importlib.metadata import version
from pathlib import Path
from urllib.request import urlopen
from tess_stars2px import tess_stars2px_function_entry
from astropy.time import Time
from datetime import datetime

cache = Path("data/ddt-recheck-context")
out = Path(__file__).resolve().parent
urls = {"sectors.html":"https://heasarc.gsfc.nasa.gov/docs/tess/sector.html",
        "allocation.csv":"https://tess.mit.edu/public/target_lists/2m/all_targets_S111_v1.csv",
        "ddt.html":"https://tess.mit.edu/science/ddt/"}
sources = []
for name, url in urls.items():
    path = cache / name
    if not path.exists():
        with urlopen(url, timeout=45) as response:
            path.write_bytes(response.read())
    sources.append(dict(path=str(path), url=url, sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
schedule = {}
for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", (cache/"sectors.html").read_text(), re.S|re.I):
    cols = [html.unescape(re.sub("<.*?>", "", c)).strip().replace("\xa0"," ") for c in re.findall(r"<td\b[^>]*>(.*?)</td>", row, re.I|re.S)]
    if cols and re.fullmatch(r"s\d+", cols[0]):
        sector = int(cols[0][1:])
        if 111 <= sector <= 134:
            ra, dec = map(float, cols[2].split(","))
            schedule[sector] = [ra,dec,float(cols[3]),cols[4],cols[5]]
assert set(schedule) == set(range(111,135))
pointings = "".join(f"{s} {ra} {dec} {roll}\n" for s,(ra,dec,roll,_,_) in sorted(schedule.items()))
targets = json.loads(Path("results/followup-planning-20261013/targets.json").read_text())["targets"]
allocation = [r for r in csv.DictReader(line for line in (cache/"allocation.csv").read_text().splitlines() if not line.startswith("#")) if r["TICID"]=="80387959"]
assert len(allocation)==1
placements = []
for t in targets:
    c = t["coordinates"]
    a = tess_stars2px_function_entry(t["tic"], c["linear_ra_j2027_deg"], c["linear_dec_j2027_deg"], sectorOverrideFile=io.StringIO(pointings))
    for sec,cam,ccd,x,y in zip(*a[3:8]):
        if sec == -1:
            continue
        placements.append(dict(tic=t["tic"],sector=int(sec),camera=int(cam),ccd=int(ccd),column=float(x),row=float(y),approx_edge_pixels=float(min(x-44,2093-x,y,2049-y))))
frozen=json.loads(Path("results/followup-80387959-qlp90-100-20261009/frozen.json").read_text())["best"]
t0,p=frozen["transit_time"],frozen["period"]
dates=[Time(datetime.strptime(v,"%Y %b %d")).tdb.jd-2457000 for v in schedule[113][3:]]
events=[t0+n*p for n in range(int((dates[0]-t0)/p)-1,int((dates[1]-t0)/p)+2) if dates[0]<=t0+n*p<dates[1]]
ddt_text=html.unescape(re.sub("<[^>]*>"," ",(cache/"ddt.html").read_text()))
assert re.search(r"104\s+Fernando Molina\s+Observation of TIC 80387959",ddt_text)
(out/"pointing.json").write_text(json.dumps(dict(sources=sources,tess_point_version=version("tess-point"),schedule=schedule,
     placements=placements,allocation=allocation,s113_nominal_midpoints_btjd=events,samples_per_event=frozen["duration"]*24*30,
     method="Published rounded boresights, 2027 target coordinates, SPOC detector convention, UTC calendar-date limits. Final availability depends on operations, downlinks and edge masks."),indent=2)+"\n")
print(placements, events)
