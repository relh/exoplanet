"""Refit archived pixel-response and target-host transit models without changing archival products."""
import os
from pathlib import Path
import sys
import subprocess
import numpy as np
from exoplanet.campaign import load_training
from exoplanet.physical_fit import fit_circular
from replay import ROOT, SECTORS, OUT, BASE, digest, load, save, workspace


def source_models():
    runs=[
        ('prf-402358350-20261011',[40,41],''),
        ('prf-motion-402358350-20261011',[40,41],''),
        ('prf-402358350-s54-20261011',[54],''),
        ('prf-402358350-s54-20261011',[54],'original-clock'),
        ('prf-402358350-s81-20261011',[81],''),
    ]
    rows=[]
    for directory,sectors,variant in runs:
        where=Path('results')/directory/variant
        tmp=workspace(f'refit-{directory}-{variant}',directory,sectors)
        subprocess.run([sys.executable,str(where/'analyze.py')], cwd=tmp,stdout=subprocess.DEVNULL,check=True)
        old=load(ROOT/where/'fits.json')['sectors']; new=load(tmp/where/'fits.json')['sectors']
        for orig,fit in zip(old,new,strict=True):
            total=0; max_abs_chi=0.
            def values(block):
                return [(h['tic'],h['chi2'],h['amplitude']) for h in block['hypotheses']]
            for prior,replay in zip([orig,*orig['events'],*orig['leave_one_out']],
                                    [fit,*fit['events'],*fit['leave_one_out']],strict=True):
                a=values(prior);b=values(replay)
                assert [x[0] for x in a]==[x[0] for x in b]
                old_values=np.array([x[1:] for x in a]);new_values=np.array([x[1:] for x in b])
                np.testing.assert_allclose(new_values,old_values,atol=1e-6,rtol=1e-6)
                max_abs_chi=max(max_abs_chi,float(max(abs(old_values[:,0]-new_values[:,0]))))
                total+=len(a)
            rows.append(dict(directory=directory,variant=variant,sector=fit['sector'],
                             full_stamp_winner=fit['hypotheses'][0]['tic'],full_stamp_fits=total,
                             max_abs_chi2_discrepancy=max_abs_chi))
            save(OUT/'source-refits.json',rows)


def shapes():
    directory='physical-402358350-20261011'
    tmp=workspace('refit-physical',directory,SECTORS)
    plan=load(ROOT/'results'/directory/'plan.json')
    old=load(ROOT/'results'/directory/'results.json')['rows']
    rows=[]
    for window in plan['windows']:
        t,y,e,_=load_training({'tic':402358350,'training_sectors':list(SECTORS)},tmp/'data',window=window)
        for prior in plan['axis_log_prior_sigmas']:
            fit=fit_circular(t,y,e,plan['seed'],plan['axis_guess'],axis_log_prior_sigma=prior)
            archived=next(r['fit'] for r in old if r['window']==window and r['prior']==prior)
            diff=fit['conditional_data_chi2']-archived['conditional_data_chi2']
            row=dict(window=window,prior=prior,best=fit['best'],archived_best=archived['best'],
                     chi2=fit['conditional_data_chi2'],diff_chi2=diff,
                     success=fit['optimization_success'],boundary=fit['boundary_hit'])
            rows.append(row)
            save(OUT/'physical-refits.json',rows)
            np.testing.assert_allclose(diff,0.,atol=1e-5)
            for parameter in archived['best']:
                np.testing.assert_allclose(fit['best'][parameter],archived['best'][parameter],rtol=1e-5,atol=1e-6)


def figure():
    from PIL import Image
    work = workspace('refit-baseline',BASE,SECTORS)
    directory = Path('results')/BASE
    for script in ['run.py','summarize.py','verify.py','verify_summary.py']:
        subprocess.run([sys.executable,str(directory/script)],cwd=work,check=True,stdout=subprocess.DEVNULL)
    archived=ROOT/'paper/figures/402-events.png'
    replay=work/directory/'event-shapes.png'
    a=np.array(Image.open(archived)); b=np.array(Image.open(replay))
    save(OUT/'figure.json',dict(archived_sha256=digest(archived),replay_sha256=digest(replay),
                                shape=list(a.shape),all_pixels_equal=bool(np.array_equal(a,b))))
    assert np.array_equal(a,b)


if __name__=='__main__':
    source_models()
    shapes()
    figure()
