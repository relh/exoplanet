"""Recheck rejected detector stamps using the documented release hash amendment."""
from pathlib import Path
import hashlib
import json
import numpy as np
from astropy.io import fits
from astropy.wcs import WCS

p=Path("results/new-epochs-80387959-20261012")
plan=json.loads((p/"plan.json").read_text())
entry=next(m for m in json.loads(Path("docs/privacy-edits.json").read_text())["edits"] if m["path"]==str(p/"plan.json"))
assert hashlib.sha256((p/"plan.json").read_bytes()).hexdigest()==entry["edited_sha256"]
rows=[]
for expected in json.loads((p/"geometry.json").read_text())["rows"]:
    sector=expected["sector"]
    src=json.loads((p/f"source-s{sector}.json").read_text())
    assert src["plan_sha256"]==entry["original_sha256"]
    record=src["files"][0]
    path=Path(record["path"])
    with path.open("rb") as inp:
        assert hashlib.file_digest(inp,"sha256").hexdigest()==record["sha256"]==expected["raw_sha256"]
    with fits.open(path) as h:
        xy=WCS(h[2].header).all_world2pix([[plan["ra"],plan["dec"]]],0)[0]
        raw=xy+[h[1].header["1CRV5P"],h[1].header["2CRV5P"]]
        np.testing.assert_allclose(raw,expected["physical_raw_xy"],atol=1e-6,rtol=0)
        assert raw[0]+2.5 < 44.5
        rows.append(dict(sector=sector,raw_column=raw[0],raw_row=raw[1],accepted_science_pixels=0,sha256=record["sha256"]))
out=dict(sectors=rows,hash_amendment=entry["path"],original_plan_sha256=entry["original_sha256"],public_plan_sha256=entry["edited_sha256"])
(Path(__file__).parent/"collateral.json").write_text(json.dumps(out,indent=2)+"\n")
