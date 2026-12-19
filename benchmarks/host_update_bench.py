#!/usr/bin/env python3
"""Incremental edit, recovery, search-index and (optional) watch benchmarks on a full prepared corpus."""
from __future__ import annotations
import argparse, json, os, re, shutil, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; NIFT=os.environ.get('NIFT_BIN','/opt/campaign/tools/nift')
def run(cmd,cwd,timeout=1200,env=None):
    tf='/tmp/fitz-time.txt'
    if os.path.exists(tf): os.unlink(tf)
    t=time.perf_counter(); p=subprocess.run(['/usr/bin/time','-v','-o',tf]+cmd,cwd=cwd,capture_output=True,text=True,timeout=timeout,env=env)
    rss=None
    try:
        m=re.search(r'Maximum resident set size \(kbytes\): (\d+)',Path(tf).read_text()); rss=round(int(m.group(1))/1024,1) if m else None
    except Exception: pass
    return {'command':cmd,'seconds':round(time.perf_counter()-t,3),'rc':p.returncode,'peak_rss_mb':rss,'stdout':p.stdout[-2500:],'stderr':p.stderr[-2500:]}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--name',required=True); ap.add_argument('--agent',action='store_true'); ap.add_argument('--out',required=True); ap.add_argument('--sizes',nargs='*',type=int,default=[1,10,100]); ap.add_argument('--watch',action='store_true'); a=ap.parse_args()
    routes=[json.loads(l) for l in (ROOT/'generated/routes.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    objs=[r for r in routes if r['family']=='objects'][:max(a.sizes)]
    key='m' if a.agent else 'meta_description'; probe=' INCREMENTAL_PROBE_7Q'
    result={'name':a.name,'agent':a.agent,'incremental':[],'recovery':{},'search_index':{},'watch':{},'machine':{}}
    try: result['machine']['nproc']=int(subprocess.check_output(['nproc'],text=True).strip())
    except Exception: pass
    for n in a.sizes:
        names=[r['name'] for r in objs[:n]]; backups={}
        for nm in names:
            p=ROOT/'generated/data/routes'/(nm+'.json'); backups[nm]=p.read_bytes()
            d=json.loads(p.read_text()); d[key]=d.get(key,'')+probe; p.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':')))
        br=run([NIFT,'build'],ROOT); changed=[]
        for nm in names:
            out=ROOT/'public'/(nm+'.html')
            changed.append(bool(out.exists() and probe.strip() in out.read_text(encoding='utf-8',errors='replace')))
        if n==1:
            out0=ROOT/'public'/(names[0]+'.html'); print('DEBUG_OUT', out0, out0.exists(), ('INCREMENTAL_PROBE_7Q' in out0.read_text(encoding='utf-8',errors='replace')) if out0.exists() else None, 'CTX', (ROOT/'generated/data/routes'/(names[0]+'.json')).read_text()[-120:], flush=True)
        for nm,b in backups.items(): (ROOT/'generated/data/routes'/(nm+'.json')).write_bytes(b)
        rr=run([NIFT,'build'],ROOT)
        restored=all(probe.strip() not in (ROOT/'public'/(nm+'.html')).read_text(encoding='utf-8',errors='replace') for nm in names)
        result['incremental'].append({'edited_records':n,'build':br,'changed_records':sum(changed),'all_changed':all(changed),'restore_build':rr,'restored':restored})
        print(a.name,'incremental',n,'build_s',br['seconds'],'changed',sum(changed),'restore_s',rr['seconds'],'restored',restored,flush=True)
    # recovery: delete output + metadata for one real page
    rel='id/object/100'; out=ROOT/'public'/(rel+'.html'); meta=ROOT/'.nift/public'/(rel+'.info.json')
    out.unlink(missing_ok=True); meta.unlink(missing_ok=True)
    rr=run([NIFT,'build'],ROOT); result['recovery']={'deleted':['public/'+rel+'.html','.nift/public/'+rel+'.info.json'],'build':rr,'recovered':out.exists()}
    print(a.name,'recovery',rr['seconds'],'recovered',out.exists(),flush=True)
    # search index rebuild
    sr=run([sys.executable,str(ROOT/'scripts/build_search_index.py')],ROOT); result['search_index']={'run':sr}
    print(a.name,'search_index',sr['seconds'],flush=True)
    if a.watch:
        nm=objs[0]['name']; p=ROOT/'generated/data/routes'/(nm+'.json'); b=p.read_bytes(); out=ROOT/'public'/(nm+'.html')
        proc=subprocess.Popen([NIFT,'build','--auto'],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        time.sleep(8)
        d=json.loads(p.read_text()); d[key]=d.get(key,'')+probe; p.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':')))
        t0=time.perf_counter(); seen=False
        while time.perf_counter()-t0<180:
            if out.exists() and probe.strip() in out.read_text(encoding='utf-8',errors='replace'): seen=True; break
            time.sleep(0.5)
        elapsed=round(time.perf_counter()-t0,3); proc.terminate()
        try: proc.wait(timeout=10)
        except Exception: proc.kill()
        p.write_bytes(b); rr=run([NIFT,'build'],ROOT)
        result['watch']={'file':nm,'watch_latency_s':elapsed,'propagated':seen,'restore_build':rr,'restored':probe.strip() not in out.read_text(encoding='utf-8',errors='replace')}
        print(a.name,'watch',elapsed,seen,'restore',rr['seconds'],flush=True)
    Path(a.out).write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__': main()
