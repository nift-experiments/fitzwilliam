#!/usr/bin/env python3
"""Full pipeline: validate -> prepare -> Nift build -> search indexes -> report.

Use --cold for a full rebuild (Nift build --all). Default incremental uses nift build.
Set NIFT_BIN to override the Nift executable (default: nift).
"""
from __future__ import annotations
import argparse, json, os, shutil, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
NIFT=os.environ.get("NIFT_BIN","nift")
def run(cmd,cwd=ROOT,env=None):
    t=time.perf_counter(); p=subprocess.run(cmd,cwd=cwd,env=env,text=True,capture_output=True)
    if p.returncode:
        sys.stderr.write(p.stdout[-4000:]+p.stderr[-4000:]); raise SystemExit(f"command failed ({p.returncode}): {' '.join(cmd)}")
    return {"command":cmd,"seconds":round(time.perf_counter()-t,3),"stdout_tail":p.stdout[-2000:],"stderr_tail":p.stderr[-2000:]}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--cold',action='store_true'); ap.add_argument('--skip-prepare',action='store_true'); ap.add_argument('--skip-search',action='store_true'); ap.add_argument('--prepare-args',default=''); a=ap.parse_args()
    t0=time.perf_counter(); stages={}; env=os.environ.copy()
    stages['validate']=run([sys.executable,str(ROOT/'scripts/fetch_data.py'),'--validate-only'],env=env)
    if not a.skip_prepare:
        cmd=[sys.executable,str(ROOT/'scripts/prepare.py')]
        if a.prepare_args: cmd += a.prepare_args.split()
        stages['prepare']=run(cmd,env=env)
    stages['nift_build']=run([NIFT,'build','--all'] if a.cold else [NIFT,'build'],env=env)
    if not a.skip_search:
        stages['search_index']=run([sys.executable,str(ROOT/'scripts/build_search_index.py')],env=env)
    report={"mode":"cold" if a.cold else "incremental","nift_bin":NIFT,"seconds":round(time.perf_counter()-t0,3),"stages":stages}
    (ROOT/'generated/build-report.json').write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({"mode":report["mode"],"seconds":report["seconds"],"stages":{k:v["seconds"] for k,v in stages.items()}},indent=2))
if __name__=='__main__': main()
