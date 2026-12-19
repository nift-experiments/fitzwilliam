#!/usr/bin/env python3
"""Complete incremental publication pipeline from changed raw dataset file(s).

Stages: prepare (change-set Go normalisation + search source update) ->
Nift incremental build -> static search index rebuild -> targeted verification.
"""
from __future__ import annotations
import argparse, json, os, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
NIFT=os.environ.get('NIFT_BIN','nift')

FAMILY_BY_DIR={'objects-json':'objects','agents-json':'agents','exhibitions-json':'exhibitions','publications-json':'publications','terminology-json':'terminology'}
SEARCH_URL_PREFIX={'objects':'/id/object/','agents':'/id/agent/','exhibitions':'/id/exhibition/','publications':'/id/publication/','terminology':'/id/terminology/'}
def update_search_indexes(changed):
    t0=time.perf_counter(); changed_records={}
    for raw in changed:
        p=Path(raw); fam=FAMILY_BY_DIR.get(p.parent.name)
        if not fam: continue
        rid=p.stem[7:] if fam=='objects' and p.stem.startswith('object-') else p.stem
        url=SEARCH_URL_PREFIX[fam]+rid
        rec=None
        if p.is_file():
            src=ROOT/'generated/search'/f'{fam}.jsonl'
            needle=('"'+url+'"').encode()
            with src.open('rb') as f:
                for line in f:
                    if needle in line:
                        rec=json.loads(line); break
        changed_records.setdefault(fam,{})[url]=(p.is_file(),rec)
    families_total=[]
    for fam,updates in changed_records.items():
        idx=ROOT/'public/search-data'/f'{fam}.json'
        if not idx.is_file(): continue
        data=json.loads(idx.read_text(encoding='utf-8'))
        by_url={}
        for i,item in enumerate(data):
            u=item.get('url') if isinstance(item,dict) else (item[1] if isinstance(item,list) and len(item)>1 else None)
            if u: by_url[u]=i
        for url,(exists,rec) in updates.items():
            if url in by_url:
                if exists and rec is not None:
                    data[by_url[url]]=rec
                else:
                    data[by_url[url]]=None
            elif exists and rec is not None:
                data.append(rec)
        data=[x for x in data if x is not None]
        idx.write_bytes(json.dumps(data,ensure_ascii=False,separators=(',',':')).encode('utf-8'))
        families_total.append((fam,len(data)))
    return {'seconds':round(time.perf_counter()-t0,3),'families':dict(families_total),'mode':'incremental-static-index'}

def run(cmd):
    t=time.perf_counter(); p=subprocess.run(cmd,cwd=ROOT,text=True,capture_output=True)
    if p.returncode:
        sys.stderr.write(p.stdout[-3000:]+p.stderr[-3000:]); raise SystemExit(f'command failed ({p.returncode}): {" ".join(cmd)}')
    return {'command':cmd,'seconds':round(time.perf_counter()-t,3),'stdout_tail':p.stdout[-1500:],'stderr_tail':p.stderr[-1500:]}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--changed',action='append',required=True); ap.add_argument('--skip-verify',action='store_true'); a=ap.parse_args()
    t0=time.perf_counter(); stages={}
    prep=[sys.executable,str(ROOT/'scripts/prepare.py')]
    for path in a.changed: prep += ['--changed',str(Path(path).resolve())]
    stages['prepare']=run(prep)
    stages['nift_build']=run([NIFT,'build'])
    stages['search_index']={'seconds':update_search_indexes(a.changed)['seconds'],'mode':'incremental-static-index'}
    if not a.skip_verify:
        ver=[sys.executable,str(ROOT/'scripts/verify_incremental.py')]
        for path in a.changed: ver += ['--changed',str(Path(path).resolve())]
        stages['verify_incremental']=run(ver)
    report={'changed':a.changed,'seconds':round(time.perf_counter()-t0,3),'stages':{k:v['seconds'] for k,v in stages.items()},'details':stages}
    (ROOT/'generated/incremental-build-report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'seconds':report['seconds'],'stages':report['stages']},indent=2))
if __name__=='__main__': main()
