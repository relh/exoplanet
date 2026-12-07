"""Compare plotted PDF vector coordinates with the data, using the labeled tick/axis calibration."""
import re
import subprocess
import numpy as np
from replay import ROOT, FOLD, SHAPE, read, save, digest

fig=ROOT/"docs/ddt-20261207"
def contents(path):
    return subprocess.check_output(["mutool","show",str(path),"pages/1/Contents"],text=True)
def coords(path):
    return np.array([(float(x),float(y)) for x,y in re.findall(r"^([-\d.]+) ([-\d.]+) [ml]$",path,re.M)])
curve=contents(fig/"frozen-folds.pdf")
box=r"([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) re W n"
shape=read(ROOT/"results"/SHAPE/"results.json")
clock=read(ROOT/"results"/FOLD/"frozen.json")["best"]
color=r"0\.0901960784 0\.337254902 0\.4156862745 RG /DeviceRGB cs"
polylines=re.findall(box+r" /A2 gs 2 J 1 j 1\s+w\s+"+color+r"(.*?)\nS",curve,re.S)
assert len(polylines)==2
# PDF-space tick centers read directly from the horizontal y-axis tick marks.
y_ticks=re.findall(r"^51\.453365 ([\d.]+) m\n47\.953365 [\d.]+ l",curve,re.M)
neg,zero,pos=map(float,y_ticks)
unit=(pos-neg)/1000.
checks=[]
for s,(left,bottom,width,height,poly) in zip([90,100],polylines):
    xy=coords(poly)
    x=(xy[:,0]-float(left))/float(width)*12-6
    y=(xy[:,1]-zero)/unit
    z=np.load(ROOT/"results"/FOLD/f"s{s}-processed.npz")
    t=24*((z["t"]-clock["transit_time"]+clock["period"]/2)%clock["period"]-clock["period"]/2)
    edges=np.arange(-6,6.01,.5)
    expected=[np.mean((z["y"][(t>=l)&(t<h)]-1)*1e6) for l,h in zip(edges,edges[1:])]
    np.testing.assert_allclose(x,edges[:-1]+.25,atol=1e-6)
    np.testing.assert_allclose(y,expected,atol=.0001)
    checks.append(dict(sector=s,n=len(y),max_ordinate_error_ppm=float(np.max(abs(y-expected)))))
curve=contents(fig/"sector-depths.pdf")
stems=re.findall(box+r" 1\.5 w .*?RG /DeviceRGB cs\s+([\d.]+ [\d.]+ m\n[\d.]+ [\d.]+ l)",curve,re.S)
assert len(stems)==6
depths=[]
for row,(left,bottom,width,height,stem) in zip(shape["rows"],stems):
    xy=coords(stem)
    ppm=(xy[:,1]-float(bottom))/float(height)*1200
    depth=float(np.mean(ppm))
    err=float(np.ptp(ppm)/2)
    reference=next(c for c in row["cases"] if c["name"]=="primary")
    np.testing.assert_allclose([depth,err],np.round([reference["depths_ppm"][0],reference["errors_ppm"][0]]),atol=.0001)
    depths.append(dict(sector=row["sector"],display_depth_ppm=round(depth),display_error_ppm=round(err)))
save("figures.json",dict(figure1_hash=digest(fig/"frozen-folds.pdf"),folded_bins=checks,figure2_hash=digest(fig/"sector-depths.pdf"),depths=depths))
