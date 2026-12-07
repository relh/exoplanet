"""Replay the original screening of this star only, with its original early-sector selection."""
from pathlib import Path
import json
from exoplanet.campaign import process_target
import numpy as np
from replay import CACHE, OUT, ROOT, save

def match(a,b):
    if isinstance(a,dict):
        assert a.keys()==b.keys()
        for k in a: match(a[k],b[k])
    elif isinstance(a,list):
        assert len(a)==len(b)
        for x,y in zip(a,b): match(x,y)
    elif isinstance(a,float): np.testing.assert_allclose(a,b,atol=1e-8,rtol=1e-8)
    else: assert a==b

old=json.loads(Path('results/solar-radius-ranks4944-5456-20261011/targets/402358350.json').read_text())
target=old['target']
assert target['training_sectors']==[40,41]
for s in target['training_sectors']:
    side=Path(f'data/lightcurves/s{s:04d}-402358350.fits.json')
    if not (CACHE/side).exists(): (CACHE/side).symlink_to(ROOT/side)
dst=CACHE/'discovery'
(dst/'targets').mkdir(parents=True,exist_ok=True)
new=process_target(target,CACHE/'data',dst)
keys=['n_trial_periods','best','screened_peaks','peaks','median_scatter_floor_ppm','disposition','clean_baseline_days']
for key in keys: match(old[key],new[key])
save(OUT/'discovery.json',dict(input_sectors=target['training_sectors'],compared=keys,
     n_trial_periods=new['n_trial_periods'],best=new['best'],disposition=new['disposition'],
     flags=[p['flags'] for p in new['screened_peaks']]))
