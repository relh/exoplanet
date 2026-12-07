"""Replay TIC 402358350 historical checks in isolated workspaces from the repository root."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
CACHE = ROOT / 'data/ddt-recheck-secondary'
LIGHT = 'lightcurves'
PIX = 'pixels'
SECTORS = (40, 41, 54, 81)
BASE = 'strongest-402358350-baselines-20261012'
TIMING = 'timing-402358350-discovery-20261011'
EXP = 'expanded-402358350-20261011'
HOLD = 'heldout-402358350-s81-20261011'


def load(path):
    return json.loads(path.read_text())


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2) + '\n')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def get(path):
    source = load(ROOT / path.with_suffix('.fits.json'))
    out = CACHE / path
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out.exists():
        if (ROOT / path).exists():
            shutil.copyfile(ROOT / path, out)
        else:
            length=source['bytes']
            def chunk(start):
                end=min(start+2**20,length)-1
                request=Request(source['url'],headers={'Range':f'bytes={start}-{end}'})
                for retry in range(3):
                    try:
                        with urlopen(request,timeout=60) as response:
                            assert response.headers['Content-Range']==f'bytes {start}-{end}/{length}'
                            data=response.read()
                            assert len(data)==end-start+1
                            return data
                    except Exception:
                        if retry==2: raise
            with ThreadPoolExecutor(max_workers=4) as pool:
                blob=b''.join(pool.map(chunk, range(0,length,2**20)))
            assert hashlib.sha256(blob).hexdigest() == source['sha256'], str(path)
            out.write_bytes(blob)
    assert digest(out) == source['sha256']
    return dict(path=str(path), url=source['url'], sha256=digest(out), bytes=out.stat().st_size)


def workspace(label, directory, sectors):
    tmp = CACHE / 'work' / label
    tmp.mkdir(parents=True, exist_ok=True)
    (tmp/'results').mkdir(exist_ok=True)
    dst = tmp/'results'/directory
    shutil.copytree(ROOT/'results'/directory, dst, dirs_exist_ok=True)
    for path in (ROOT/'results').iterdir():
        if path.name != directory and not (tmp/'results'/path.name).exists():
            (tmp/'results'/path.name).symlink_to(path)
    for folder in ['data/lightcurves','data/pixels']:
        (tmp/folder).mkdir(parents=True, exist_ok=True)
    for sector in sectors:
        for folder, name in [(LIGHT, f's{sector:04d}-402358350.fits'),(PIX, f'402358350-s{sector:04d}.fits')]:
            link = tmp/'data'/folder/name
            if not link.exists(): link.symlink_to(CACHE/'data'/folder/name)
            sidecar = link.with_suffix('.fits.json')
            if not sidecar.exists(): sidecar.symlink_to(ROOT/'data'/folder/sidecar.name)
    for name in ['prf','targeting','catalogs','external','resolved-followup-402-20261013','paper-vetting-402358350-20261012','refereed-vetting-20261012','web-402358350-20261012','extension-402358350-5546257-20261012']:
        if not (tmp/'data'/name).exists():
            (tmp/'data'/name).symlink_to(ROOT/'data'/name)
    if not (tmp/'src').exists(): (tmp/'src').symlink_to(ROOT/'src')
    return tmp


def main():
    paths = [Path('data')/folder/name for s in SECTORS for folder,name in
             [(LIGHT, f's{s:04d}-402358350.fits'), (PIX, f'402358350-s{s:04d}.fits')]]
    with ThreadPoolExecutor(max_workers=4) as pool:
        save(OUT/'retrieval.json', list(pool.map(get, paths)))
    jobs = [
        ('review-402358350-20261011',[40,41],['verify.py']),
        ('novelty-402358350-20261011',[],['verify.py']),
        ('external-coverage-402358350-20261011',[],['verify.py']),
        ('gaia-402358350-scene-20261011',[],['verify.py']),
        (TIMING,[40,41],['verify.py']),
        (EXP,[40,41,54],['verify.py']),
        (HOLD,SECTORS,['verify.py']),
        (BASE,SECTORS,['verify.py','verify_summary.py']),
        ('paper-vetting-402358350-20261012',SECTORS,['verify.py']),
        ('physical-402358350-20261011',SECTORS,['verify.py']),
        ('sap-pdc-402358350-20261011',SECTORS,['verify.py']),
        ('telemetry-402358350-20261011',SECTORS,['verify.py']),
        ('secondary-sectors-402358350-20261011',SECTORS,['verify.py']),
        ('secondary-402358350-s81-20261012',SECTORS,['verify.py']),
        ('prf-402358350-20261011',[40,41],['verify_raw.py','verify.py']),
        ('prf-motion-402358350-20261011',[40,41],['verify.py']),
        ('prf-402358350-s54-20261011',[54],['verify.py','original-clock/verify.py']),
        ('prf-402358350-s81-20261011',[81],['verify.py']),
        ('resolved-followup-402-20261013',[],['verify_metadata.py','verify_ztf.py']),
        ('web-402358350-20261012',[],['verify.py','verify_ztf.py']),
        ('extension-402358350-5546257-20261012',SECTORS,['verify.py']),
    ]
    outcome = []
    for directory,sectors,scripts in jobs:
        tmp = workspace(directory,directory,sectors)
        for script in scripts:
            run = subprocess.run([sys.executable, f'results/{directory}/{script}'],cwd=tmp,
                                 env={**os.environ,'OPENBLAS_NUM_THREADS':'1','PYTHONPATH':str(ROOT/'src')},
                                 capture_output=True,text=True)
            print(directory, script, run.returncode, run.stderr[-380:], flush=True)
            outcome.append(dict(directory=directory,script=script,sha256=digest(ROOT/'results'/directory/script),
                                returncode=run.returncode,output=run.stdout.strip()[-500:],
                                error=run.stderr.replace(str(CACHE),'<isolated-cache>').replace(str(ROOT),'<repository>')[-900:]))
            save(OUT/'checks.json',outcome)
    if any(row['returncode'] for row in outcome):
        raise RuntimeError('See checks.json for failed verification commands')


if __name__ == '__main__':
    main()
