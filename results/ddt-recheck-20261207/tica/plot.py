"""Plot the measured 3 x 3 flux at its original ephemeris."""
import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

out=Path(__file__).parent
raw=list(csv.DictReader((out/'photometry.csv').open()))
fig,axes=plt.subplots(1,2,sharey=True,figsize=(8.0,2.95),layout='constrained')
for cycle,ax,date in zip([667,668],axes,['27 November 2026','1 December 2026']):
    rows=[r for r in raw if r['use']=='True' and int(r['cycle'])==cycle]
    t=np.array([float(r['offset']) for r in rows])
    f=np.array([float(r['flux3']) for r in rows])
    D=.092736
    baseline=abs(t)>D
    norm=np.polyval(np.polyfit(t[baseline],f[baseline],1),t)
    ppm=(f/norm-1)*1e6
    ax.axvspan(-D*12,D*12,color='#f8deae',label='Predicted event')
    ax.axhline(0,color='#696969',lw=.8)
    ax.scatter(t*24,ppm,color='#b5bdc1',s=4)
    bins=np.arange(-7,7.5,.5)
    means=[np.mean(ppm[(24*t>=lo)&(24*t<hi)]) if np.any((24*t>=lo)&(24*t<hi)) else np.nan for lo,hi in zip(bins,bins[1:])]
    ax.plot(bins[:-1]+.25,means,'o-',c='#285e70',ms=3,lw=1,label='30-minute mean')
    ax.set(xlim=(-7,7),title=date,xlabel='Hours from predicted midpoint')
    ax.spines[['right','top']].set_visible(False)
axes[0].set_ylabel('Relative flux (ppm)')
fig.legend(*axes[0].get_legend_handles_labels(),loc='outside lower center',ncol=2,frameon=False)
fig.savefig(out/'sector111-events.png',dpi=175)
