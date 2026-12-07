"""Measure both square apertures at the unchanged times and check baseline uncertainty."""
import csv
import json
from pathlib import Path

import numpy as np
from scipy.stats import linregress

out = Path(__file__).parent
D = 0.092736


def fit(t, flux, cadence):
    inside = np.abs(t) < D / 2
    outside = (np.abs(t) > D) & (np.abs(t) <= 3*D)
    assert min(sum(inside), sum(outside & (t<0)), sum(outside & (t>0))) >= 10
    X = np.column_stack((np.ones(len(t)), t))
    Xbase = X[outside]
    coef = np.linalg.lstsq(Xbase, flux[outside], rcond=None)[0]
    baseline = X @ coef
    depth = np.mean(1-flux[inside]/baseline[inside])
    resid = flux[outside]-baseline[outside]
    scatter = np.sqrt(np.sum(resid**2)/(len(resid)-2))
    g = (flux[inside,None]*X[inside]/baseline[inside,None]**2).mean(axis=0)
    variance = scatter**2 * (sum(baseline[inside]**-2)/sum(inside)**2
                                + g @ np.linalg.solve(Xbase.T @ Xbase, g))
    # Independent solver and finite-difference sensitivity to the raw flux.
    def independently_fit(f):
        result=linregress(t[outside], f[outside])
        b = result.intercept+result.slope*t[inside]
        return np.mean((b-f[inside])/b)
    independent = independently_fit(flux)
    assert abs(independent-depth)<1e-12
    delta=np.zeros(len(flux))
    gradient=[]
    for j in range(len(flux)):
        delta[j]=1
        gradient.append((independently_fit(flux+delta)-independently_fit(flux-delta))/2)
        delta[j]=0
    assert np.isclose(variance,scatter**2*np.dot(gradient,gradient),rtol=1e-6,atol=1e-16)
    synthetic=baseline.copy()
    synthetic[inside]*=1-600e-6
    assert abs(independently_fit(synthetic)-600e-6)<1e-12
    blocks=[]
    for segment in np.split(np.arange(len(resid)),np.nonzero(np.diff(cadence[outside])!=1)[0]+1):
        for first in range(0,len(segment)-9,10):
            blocks.append(np.mean(resid[segment[first:first+10]]))
    assert len(blocks)>2
    beta=max(1,np.std(blocks,ddof=1)*np.sqrt(10)/scatter)
    return dict(n=int(sum(inside)), left=int(sum(outside&(t<0))),right=int(sum(outside&(t>0))),
                depth_ppm=float(depth*1e6),white_error_ppm=float(np.sqrt(variance)*1e6),
                block10_error_ppm=float(beta*np.sqrt(variance)*1e6),block10_beta=float(beta),n_blocks=len(blocks))


raw=list(csv.DictReader((out/'photometry.csv').open()))
summary={}
for width in (3,5):
    events=[]
    for cycle in (667,668):
        rows=[r for r in raw if r["use"]=="True" and int(r["cycle"])==cycle]
        t=np.array([float(r["offset"]) for r in rows])
        values=np.array([float(r[f"flux{width}"]) for r in rows])
        counts=np.array([int(r["cadence"]) for r in rows])
        events.append(fit(t,values,counts))
    combined={}
    for model in ['white','block10']:
        err=np.array([r[f"{model}_error_ppm"] for r in events])
        depth=np.average([r['depth_ppm'] for r in events],weights=1/err**2)
        uncertainty=1/np.sqrt(sum(1/err**2))
        combined[model]=dict(depth_ppm=depth,error_ppm=uncertainty,snr=depth/uncertainty)
    summary[f"square{width}"]=dict(events=events,combined=combined)
(out/'measurements.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
