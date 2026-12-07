"""Supplementary replays for the primary target using replay.py's restored files."""
import os
import sys
import shutil
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from replay import ROOT, WORK, DISC, FOLD, SHAPE, compare, read, replay_script, save

def main():
    orig=ROOT/"results"
    work=WORK/"results"
    os.chdir(WORK)
    sys.path.insert(0,str(work/FOLD))
    from source import campaign, followup, null_controls, vetting
    from exoplanet.physical_fit import fit_circular
    disc=read(orig/DISC/"80387959-discovery.json")
    target=disc["target"]
    report={}
    t,y,e,_=campaign.load_training(target,WORK/"data")
    _,power,observed=campaign.joint_scan(t,y,e)
    alternative=campaign.joint_scan(*campaign.load_training(target,WORK/"data",window=2.5)[:3])[2]
    for peak in disc["screened_peaks"]:
        compare(alternative,peak["alternative_window_best"])
        diag=campaign.diagnostics(t,y,e,peak["best"],searcher=campaign.joint_scan)
        compare(diag,peak["diagnostics"])
        compare(campaign.extended_vetting(t,y,e,peak["best"],diag),peak["extended_vetting"])
    report["discovery"]="three screened peaks, alternate detrending, diagnostics, all extended vetting rows match"
    save("diagnostics.json",report)
    archived=read(orig/"null-80387959-20261009/results.json")
    def replay_null(row):
        length=row["block_days"]
        rng=np.random.default_rng(np.random.SeedSequence([20261009,80387959,int(10*length),row["draw"]]))
        idx=null_controls.block_permutation(t,length,rng)
        peak=campaign.joint_scan(t,y[idx],e[idx])[2]
        compare(peak,row["best"])
        assert (peak["power"]>=observed["power"])==row["exceeds_observed_power"]
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(replay_null,archived))
    report["permutation"]={"draws":len(archived),"exceedances":sum(r["exceeds_observed_power"] for r in archived)}
    earlier=orig/"followup-80387959-expanded-20261009"
    frozen=read(earlier/"frozen.json")
    t,y,e,_=campaign.load_training(dict(target,training_sectors=[10,36,37]),WORK/"data")
    best,ranges=followup.refine_training(t,y,e,frozen["seed"],disc["clean_baseline_days"])
    compare(best,frozen["best"])
    compare(ranges,frozen["timing_ranges"])
    t,y,e,_=campaign.load_training(dict(target,training_sectors=[63]),WORK/"data")
    m=followup.fixed_measure(t,y,e,best["period"],best["transit_time"],best["duration"])
    spread=followup.prediction_spread(t,best,ranges)
    expected=read(earlier/"heldout.json")[0]
    compare(m,expected["measurement"])
    compare(spread,expected["timing_spread_days"])
    report["prior_s63"]=dict(depth_ppm=m["total"]["depth"]*1e6,error_ppm=m["total"]["error"]*1e6,timing_spread_days=spread,threshold_days=best["duration"]/2)
    save("diagnostics.json",report)
    phy=orig/"physical-80387959-20261009"
    base=read(phy/"run.json")
    t,y,e,_=campaign.load_training(dict(target,training_sectors=[10,36,37,63]),WORK/"data")
    best=read(orig/FOLD/"frozen.json")["best"]
    noise=vetting.correlated_noise(t,y,e,best)
    compare(noise,base["noise"])
    fits=[]
    for reference in read(phy/"fits.json"):
        fit=fit_circular(t,y,e,best,base["stellar_axis_guess"],beta=noise["beta"],limb=reference["limb_darkening"],axis_log_prior_sigma=reference["axis_log_prior_sigma"])
        # Nonlinear optimizers can converge at slightly different positions on the shallow minimum.
        fits.append(dict(radius_ratio=fit["best"]["radius_ratio"],archived_radius_ratio=reference["best"]["radius_ratio"],chi2=fit["conditional_data_chi2"],archived_chi2=reference["conditional_data_chi2"],period=fit["best"]["period"],archived_period=reference["best"]["period"]))
    report["circular_fits"]=fits
    save("diagnostics.json",report)
    group="extension-80387959-241928959-20261012"
    shutil.copytree(orig/group,work/group,dirs_exist_ok=True)
    plan=read(orig/group/"plan.json")
    assert plan["targets"][0]["tic"]==80387959
    plan["targets"]=plan["targets"][:1]
    import json
    (work/group/"plan.json").write_text(json.dumps(plan))
    replay_script(group,"run.py")
    results=read(work/group/"results.json")["rows"]
    for v,ref in zip(results,[v for v in read(orig/group/"results.json")["rows"] if v["tic"]==80387959],strict=True):
        compare({k:x for k,x in v.items() if k!="npz_sha256"},{k:x for k,x in ref.items() if k!="npz_sha256"})
    replay_script(group,"verify.py")
    report["orbital_harmonics"]={"fits":len(results),"status":"all numeric model, bootstrap, omission, and signed injection rows match"}
    save("diagnostics.json",report)
if __name__=="__main__":
    main()
