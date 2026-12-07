"""Run tracked historical verification programs offline against disposable output copies."""
import concurrent.futures
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
CACHE = ROOT / "data/ddt-recheck-context"
CACHE.mkdir(exist_ok=True, parents=True)
PAPER = json.loads((ROOT / "paper/evidence-manifest.json").read_text())
published = {r["path"] for r in PAPER["source_records"]}
paths = subprocess.check_output(["git", "ls-files", "results"], text=True).splitlines()
jobs = [p for p in paths if Path(p).name.startswith("verify") and p.endswith(".py")]
jobs += ["results/followup-planning-20261013/review402.py",
         "results/resolved-followup-803-20261013/review_planning.py"]
jobs = [p for p in jobs if not p.startswith("results/ddt-recheck-20261207/")]
jobs.sort(key=lambda p: (p not in published, p))
def replay(script):
    parent = (ROOT / script).parent
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
        destination = Path(tmp) / "copy"
        subprocess.run(["cp", "-a", "--reflink=auto", str(parent), str(destination)], check=True)
        mounts = []
        for layer in sorted((CACHE/"mirror").glob("*")):
            mounts.extend(["--ro-bind", str(layer), str(ROOT/"data"/layer.name)])
        if script.endswith("/verify_gaia.py") and "triceratops-" in script:
            gaia = Path(tmp)/"gaia"
            shutil.copytree(ROOT/"data/triceratops-20261013",gaia)
            mounts.extend(["--bind",str(gaia),str(ROOT/"data/triceratops-20261013")])
        collateral_outputs = {
            "results/pixels-267545898-s27-20261011/verify.py": "pixels-267545898-s27-retained-20261011",
            "results/prf-430216116-20261011/verify_pixels.py": "pixels-430216116-s43-20261011",
            "results/source-check-96166003-20261011/verify.py": "source-check-236317267-20261011",
            "results/qlp-faint-midradius-remaining-one-20261011/verify_controls.py": "qlp-faint-midradius-remaining-one-injections-20261011",
        }
        if script in collateral_outputs:
            other = ROOT / "results" / collateral_outputs[script]
            copy = Path(tmp) / "secondary-output"
            shutil.copytree(other,copy)
            mounts.extend(["--bind", str(copy), str(other)])
        interpreter = sys.executable
        if script.endswith("triceratops-20261013/verify_gaia.py") and (CACHE/"env/bin/python").exists():
            interpreter = str(CACHE/"env/bin/python")
        args = [script]
        historical_eop = parent.name in {
            "followup-planning-20261013", "observing-access-20261013", "site-visibility-20261013",
            "t17-feasibility-20261013", "t17-review-20261013"
        } or script.endswith("/review_planning.py")
        if historical_eop:
            # Use the locked bundled historical Earth-orientation predictions at their saved ages.
            args = ["-c","from astropy.utils import iers; import runpy,sys; "
                    "iers.conf.auto_download=False; iers.conf.auto_max_age=None; "
                    "runpy.run_path(sys.argv[1],run_name='__main__')",script]
        cmd = ["bwrap", "--die-with-parent", "--unshare-net", "--unshare-pid", "--new-session", "--ro-bind", "/", "/",
               "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
               "--ro-bind", sys.prefix, sys.prefix, "--bind", str(destination), str(parent),
               *mounts, "--chdir", str(ROOT), interpreter, *args]
        env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
                   UV_PROJECT_ENVIRONMENT=sys.prefix, UV_NO_SYNC="1", UV_OFFLINE="1", UV_CACHE_DIR="/tmp/uv-cache",
                   MPLCONFIGDIR="/tmp/matplotlib", PYTHONDONTWRITEBYTECODE="1")
        try:
            out = subprocess.run(cmd, env=env, capture_output=True, timeout=300)
            errors = out.stderr.decode(errors="replace").splitlines()
            detail = next((line for line in reversed(errors) if line.strip()), "") if out.returncode else ""
            detail = detail.replace(str(ROOT) + "/", "").replace(str(Path.home()), "~")
            trace = [line.strip().replace(str(ROOT)+"/","") for line in errors if 'File "' in line and "results/" in line]
            return dict(program=script, passed=out.returncode == 0, returncode=out.returncode,
                        historical_eop=historical_eop, failure_site=trace[-1][:240] if trace and out.returncode else "",
                        detail=detail[:400], paper_manifest=script in published)
        except subprocess.TimeoutExpired:
            return dict(program=script, passed=False, detail="300 s timeout", paper_manifest=script in published)
if __name__ == "__main__":
    selection = set(sys.argv[1:])
    output = HERE / "replays.json"
    rows = json.loads(output.read_text()) if selection and output.exists() else []
    requested = [p for p in jobs if not selection or p in selection]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for row in pool.map(replay, requested):
            rows = [r for r in rows if r["program"] != row["program"]]
            rows.append(row)
            temporary = output.with_suffix(".tmp")
            temporary.write_text(json.dumps(rows, indent=2) + "\n")
            temporary.replace(output)
    print(sum(r["passed"] for r in rows), "/", len(rows))
