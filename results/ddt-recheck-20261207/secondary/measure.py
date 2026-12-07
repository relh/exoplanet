"""Independent measurement from the four archived TESS-SPOC light curves (repository cwd)."""
import json
from pathlib import Path
import numpy as np
from astropy.io import fits
from exoplanet.integrity import verify_hdus

OUT = Path(__file__).resolve().parent
RAW = Path('data/ddt-recheck-secondary/data/lightcurves')
PLAN = Path('results/strongest-402358350-baselines-20261012/plan.json')


def measure(time, flux, sigma, center, duration, degree, radius):
    x = (time-center)/duration
    left = (x > -radius) & (x < -1)
    right = (x < radius) & (x > 1)
    inner = abs(x) < .5
    counts = [int(mask.sum()) for mask in (inner, left, right)]
    if min(counts[1:]) < 10 or counts[0] < 3:
        return dict(counts=counts)
    outside = left | right
    neighbor = np.diff(time[outside]) < 1.5 * np.median(np.diff(time))
    delta = np.diff(flux[outside])[neighbor]
    floor = (1.4826 / np.sqrt(2) * np.median(abs(delta-np.median(delta)))) if len(delta)>=10 else 0.
    error = np.maximum(sigma, floor)
    # Centering flux at one avoids subtracting large numbers in the coefficient fit.
    X = np.polynomial.polynomial.polyvander(x,degree)
    A = X[outside] / error[outside,None]
    coeff, _, _, _ = np.linalg.lstsq(A,(flux[outside]-1)/error[outside],rcond=None)
    weights = error[inner]**-2
    mean_x = np.average(X[inner],axis=0,weights=weights)
    depth = mean_x @ coeff - np.average(flux[inner]-1,weights=weights)
    cov = np.linalg.inv(A.T@A)
    chi = np.sum(((flux[outside]-1-X[outside]@coeff)/error[outside])**2)
    scale = max(1.,np.sqrt(chi/(sum(outside)-len(coeff))))
    uncertainty = scale*np.sqrt(1/weights.sum() + mean_x@cov@mean_x)
    return dict(counts=counts,depth_ppm=depth*1e6,error_ppm=uncertainty*1e6)


def main():
    plan = json.loads(PLAN.read_text())
    clock = plan['clock']
    period, duration, epoch = (clock[key] for key in ['period','duration','transit_time'])
    by_method = {}
    for sector in plan['sectors']:
        path=RAW/f's{sector:04d}-402358350.fits'
        with fits.open(path) as h:
            assert all(v['checksum']=='verified' for v in verify_hdus(path,h))
            assert h[0].header['TICID']==402358350 and h[0].header['SECTOR']==sector
            data=h[1].data
            good=(data['QUALITY']==0) & np.isfinite(data['TIME'])
            for key in ['SAP_FLUX','PDCSAP_FLUX','SAP_FLUX_ERR','PDCSAP_FLUX_ERR']:
                good &= np.isfinite(data[key]) & (data[key]>0)
            time=data['TIME'][good].astype(float)
            first=int(np.ceil((min(time)-epoch)/period))
            last=int(np.floor((max(time)-epoch)/period))
            for stream in plan['streams']:
                flux=data[stream+'_FLUX'][good].astype(float)
                med=np.median(flux)
                sigma=data[stream+'_FLUX_ERR'][good].astype(float)/med
                for degree in plan['baseline_degrees']:
                    for radius in plan['baseline_outer_duration_multiples']:
                        key=(stream,degree,radius)
                        records=by_method.setdefault(key,[])
                        for cycle in range(first,last+1):
                            center=cycle*period+epoch
                            result=measure(time,flux/med,sigma,center,duration,degree,radius)
                            result.update(sector=sector,cycle=cycle,matched_controls=[])
                            for off in plan['control_offsets']:
                                ctrl=measure(time,flux/med,sigma,center+off*period,duration,degree,radius)
                                if 'depth_ppm' not in result or 'depth_ppm' not in ctrl: continue
                                if all(.8*a <= b <= 1.2*a for a,b in zip(result['counts'],ctrl['counts'])):
                                    result['matched_controls'].append(dict(offset=off,**ctrl))
                            records.append(result)
    matrix=[]
    omission=[]
    for (stream,degree,radius),records in sorted(by_method.items()):
        usable=[r for r in records if 'depth_ppm' in r]
        depth=np.array([r['depth_ppm'] for r in usable]); err=np.array([r['error_ppm'] for r in usable]); w=err**-2
        for i in range(len(depth)):
            keep=np.arange(len(depth))!=i
            omission.append(np.average(depth[keep],weights=w[keep]))
        matrix.append(dict(stream=stream,degree=degree,outer_D=radius,
                           combined_ppm=np.average(depth,weights=w),uncertainty_ppm=1/np.sqrt(sum(w)),
                           events=records,controls_deeper=sum(int(c['depth_ppm']>=r['depth_ppm']) for r in usable for c in r['matched_controls'])))
    old=json.loads(PLAN.with_name('summary.json').read_text())['methods']
    for row in matrix:
        saved=next(r for r in old if (r['kind'],r['degree'],r['outer'])==(row['stream'],row['degree'],row['outer_D']))
        np.testing.assert_allclose([row['combined_ppm'],row['uncertainty_ppm']],
                                   1e6*np.array([saved['depth']['depth'],saved['depth']['error']]),atol=1e-6,rtol=0)
        assert row['controls_deeper']==saved['controls_at_least_event_depth']
    (OUT/'measurements.json').write_text(json.dumps(dict(clock=clock,methods=matrix,
              min_omission_ppm=min(omission),max_omission_ppm=max(omission)),indent=2)+'\n')


if __name__=='__main__':
    main()
