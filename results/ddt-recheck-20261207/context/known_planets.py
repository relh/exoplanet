"""Repeat the original five known-planet searches using only their selected training data."""
from pathlib import Path
import hashlib
import json
from exoplanet.campaign import process_target
import numpy as np

cache = Path("data/ddt-recheck-context")
out = Path(__file__).parent
selection = Path("results/solar-radius-positive-controls-20261011")
original = Path("results/solar-radius-positive-controls-run-20261011")
destination = cache/"known-planets"
(destination/"targets").mkdir(parents=True,exist_ok=True)
controls = json.loads((selection/"selected-controls.json").read_text())
runs=[]
for target in json.loads((selection/"selected.json").read_text()):
    tic = target["tic"]
    old=json.loads((original/"targets"/f"{tic}.json").read_text())
    for row in old["data"]:
        path=cache/"mirror/lightcurves"/f"s{row['sector']:04d}-{tic}.fits"
        assert hashlib.sha256(path.read_bytes()).hexdigest()==row["source"]["sha256"]
    result=process_target(target,cache/"mirror",destination)
    assert result["status"]=="screened" and old["disposition"]==result["disposition"]
    np.testing.assert_allclose([p["period"] for p in result["peaks"]],[p["period"] for p in old["peaks"]],rtol=1e-9)
    assert [p["flags"] for p in result["screened_peaks"]]==[p["flags"] for p in old["screened_peaks"]]
    period = float(next(c for c in controls if c["tic"]==tic)["catalog_planet"]["pl_orbper"])
    match=any(abs(p["period"]/period-1)<.01 for p in result["peaks"])
    passed=any(abs(p["best"]["period"]/period-1)<.01 and not p["flags"] for p in result["screened_peaks"])
    runs.append(dict(tic=tic,catalog_period=period,top_three_match=match,passes=passed))
assert sum(r["passes"] for r in runs)==2 and sum(r["top_three_match"] for r in runs)==4
(out/"known-planets.json").write_text(json.dumps(runs,indent=2)+"\n")
