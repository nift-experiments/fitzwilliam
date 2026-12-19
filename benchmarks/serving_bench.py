#!/usr/bin/env python3
"""Serving comparison: bounded Laravel baseline (ordinary / full-page cache) vs Nift static (faithful / agent)."""
from __future__ import annotations
import argparse, json, re, subprocess, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TARGETS={
 'laravel_ordinary':('http://127.0.0.1:8090',False),
 'laravel_full_page_cache':('http://127.0.0.1:8092',True),
 'nift_faithful_static':('http://127.0.0.1:8091',False),
 'nift_agent_static':('http://127.0.0.1:8093',False),
}
def parse_wrk(out):
    d={}
    m=re.search(r'Requests/sec:\s+([\d.]+)',out); d['requests_per_sec']=float(m.group(1)) if m else None
    m=re.search(r'Transfer/sec:\s+([\d.]+\w+)',out); d['transfer_per_sec']=m.group(1) if m else None
    m=re.search(r'Latency\s+([\d.]+\w+)\s+([\d.]+)ms\s+([\d.]+)ms\s+([\d.]+)ms',out)
    if m: d['latency']={'avg':m.group(2)+'ms','stdev':m.group(3)+'ms','max':m.group(4)+'ms','raw':m.group(0)}
    m=re.search(r'Req/Sec\s+([\d.]+\w+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)',out)
    if m: d['req_per_sec_stats']={'avg':m.group(1),'stdev':m.group(2),'max':m.group(3)}
    m=re.search(r'(\d+) requests in ([\d.]+)s, ([\d.]+)(\w+) read',out)
    if m: d['requests']=int(m.group(1)); d['duration_s']=float(m.group(2)); d['bytes_read']=m.group(3)+m.group(4)
    d['non_2xx_or_errors']=len(re.findall(r'Non-2xx responses:',out))
    return d
def wrk(url,threads,conns,duration,lua=None):
    cmd=['wrk','-t',str(threads),'-c',str(conns),'-d',str(duration)+'s','--latency']
    if lua: cmd += ['-s',str(lua)]
    cmd.append(url)
    t=time.perf_counter(); p=subprocess.run(cmd,text=True,capture_output=True,timeout=duration+60)
    return {'command':cmd,'seconds':round(time.perf_counter()-t,2),'rc':p.returncode,'parsed':parse_wrk(p.stdout),'stdout':p.stdout[-3000:],'stderr':p.stderr[-1000:]}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--routes',default='benchmarks/representative-routes.txt'); ap.add_argument('--out',default='investigation/serving-bench.json'); ap.add_argument('--duration',type=int,default=8); a=ap.parse_args()
    routes=[l.strip() for l in Path(a.routes).read_text().splitlines() if l.strip() and not l.startswith('#')]
    lua=Path('/tmp/fitz-mixed.lua'); lua.write_text('local routes={'+','.join(json.dumps(r) for r in routes)+'}\nlocal i=0\nfunction request()\n  i=(i%#routes)+1\n  return wrk.format("GET", routes[i])\nend\n')
    result={'timestamp':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'routes':routes,'targets':{},'machine':{}}
    try:
        result['machine']['cpu']=subprocess.check_output(['bash','-lc','lscpu | grep "Model name" | sed "s/.*: *//"'],text=True).strip()
        result['machine']['nproc']=subprocess.check_output(['nproc'],text=True).strip()
    except Exception: pass
    for name,(base,cache) in TARGETS.items():
        res={'base':base,'cache_mode':'full-page cache (warm)' if cache else 'ordinary/static','checks':{},'single':{},'mixed':{}}
        # warm full-page cache over the representative routes before measuring/checking warm cache
        if cache:
            wrk(base+'/',2,2,2,lua)
        for r in routes[:12]:
            p=subprocess.run(['curl','-sS','-o','/dev/null','-w','%{http_code}','-D','/tmp/hdr',base+r],text=True,capture_output=True)
            res['checks'][r]={'status':p.stdout.strip(),'cache_header':next((l.split(':',1)[1].strip() for l in Path('/tmp/hdr').read_text().splitlines() if l.lower().startswith('x-page-cache')),None)}
        res['single']['object_10']={}
        for c in [1,4,16]:
            res['single']['object_10'][f'c{c}']=wrk(base+'/id/object/10',min(4,c),c,a.duration)
        res['mixed']['c16']=wrk(base+'/',4,16,a.duration,lua)
        result['targets'][name]=res
        Path(a.out).write_text(json.dumps(result,indent=2)+'\n')
        print(name, {k:v['parsed'].get('requests_per_sec') for k,v in res['single']['object_10'].items()}, 'mixed',res['mixed']['c16']['parsed'].get('requests_per_sec'),flush=True)
if __name__=='__main__': main()
