#!/usr/bin/env python3
"""Subset scaling curve for both migrations in isolated work directories."""
from __future__ import annotations
import argparse, json, os, re, shutil, subprocess, sys, time
from pathlib import Path
REPOS={'fitzwilliam':Path('/root/repos/fitzwilliam'),'fitzwilliam-agent':Path('/root/repos/fitzwilliam-agent')}
def timed(cmd,cwd,env=None,timeout=1800):
    tf='/tmp/scale-time.txt'
    if os.path.exists(tf): os.unlink(tf)
    t=time.perf_counter(); p=subprocess.run(['/usr/bin/time','-v','-o',tf]+cmd,cwd=cwd,capture_output=True,text=True,timeout=timeout,env=env)
    rss=None
    try:
        m=re.search(r'Maximum resident set size \(kbytes\): (\d+)',Path(tf).read_text()); rss=round(int(m.group(1))/1024,1) if m else None
    except Exception: pass
    return {'seconds':round(time.perf_counter()-t,3),'rc':p.returncode,'peak_rss_mb':rss,'stderr_tail':p.stderr[-800:],'stdout_tail':p.stdout[-800:]}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--sizes',nargs='*',type=int,default=[1000,10000,50000]); ap.add_argument('--out',default='/root/out/scaling-bench.json'); a=ap.parse_args()
    result={'sizes_per_family':a.sizes,'implementations':{},'machine':{'nproc':int(subprocess.check_output(['nproc'],text=True).strip()),'cpu':subprocess.check_output(['bash','-lc','lscpu | grep "Model name" | sed "s/.*: *//"'],text=True).strip()}}
    for name,src in REPOS.items():
        rows=[]; work=Path('/root/work')/f'fitz-scale-{name}'
        for n in a.sizes:
            if work.exists(): shutil.rmtree(work)
            work.mkdir(parents=True)
            for sub in ['scripts','templates','public/assets','.nift']:
                s=src/sub
                if s.exists(): shutil.copytree(s,work/sub,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
            (work/'.data').mkdir(); (work/'.data/raw-data').symlink_to('/root/upstream/raw-data')
            pr=timed([sys.executable,'scripts/prepare.py','--force','--limit-per-family',str(n)],work,env={**os.environ,'FITZ_DATA_DIR':str(work/'.data')})
            summary=json.loads((work/'investigation/route-inventory-summary.json').read_text()) if pr['rc']==0 else {}
            br=timed(['/opt/campaign/tools/nift','build','--all'],work,env={**os.environ,'FITZ_DATA_DIR':str(work/'.data')})
            sr=timed([sys.executable,'scripts/build_search_index.py'],work,env={**os.environ,'FITZ_DATA_DIR':str(work/'.data')})
            out_bytes=0
            if (work/'public').exists():
                for p in (work/'public').rglob('*'):
                    if p.is_file(): out_bytes+=p.stat().st_size
            row={'limit_per_family':n,'routes':summary.get('canonical_routes'),'families':summary.get('families'),'prepare':pr,'nift_build_all':br,'search_index':sr,'output_bytes':out_bytes}
            rows.append(row); print(name,n,row['routes'],pr['seconds'],br['seconds'],sr['seconds'],flush=True)
            result['implementations'].setdefault(name,[]).append(row)
            Path(a.out).write_text(json.dumps(result,indent=2)+'\n')
        if work.exists(): shutil.rmtree(work)
if __name__=='__main__': main()
