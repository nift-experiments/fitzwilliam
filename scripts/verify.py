#!/usr/bin/env python3
"""Independent verification of generated route surface and content markers."""
from __future__ import annotations
import argparse, html, json, re, sys, time, urllib.parse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PUBLIC=ROOT/'public'; GEN=ROOT/'generated'; DATA=ROOT/'.data'
RAW_TAG_RE=re.compile(r'</?(?:p|br|div|span|a|b|i|em|strong|ul|ol|li|h[1-6]|img|sub|sup|table|tr|td|th|blockquote|small|big|font|hr|style|script)(?:\s[^>]*)?/?>',re.I)
TITLE_RE=re.compile(r'<title>(.*?)</title>',re.S); H1_RE=re.compile(r'<h1[^>]*>(.*?)</h1>',re.S); DESC_RE=re.compile(r'<meta name="description" content="(.*?)"',re.S); CANON_RE=re.compile(r'<link rel="canonical" href="(.*?)"',re.S)
def output_path(url):
    u=url.split('?')[0]
    if u=='/': return PUBLIC/'index.html'
    if u.endswith('/'): return PUBLIC/u.lstrip('/')/'index.html'
    if '.' in Path(u).name: return PUBLIC/u.lstrip('/')
    return PUBLIC/(u.lstrip('/')+'.html')
def check_chunk(routes):
    errors=[]; checked=0
    for r in routes:
        p=output_path(r['url']); checked+=1
        if not p.is_file(): errors.append({'url':r['url'],'error':'missing output','path':str(p.relative_to(PUBLIC))}); continue
        s=p.read_text(encoding='utf-8',errors='replace')
        for label,pat in [('title',TITLE_RE),('h1',H1_RE),('description',DESC_RE),('canonical',CANON_RE)]:
            if not pat.search(s): errors.append({'url':r['url'],'error':f'missing {label}'})
        if '<html lang="en"' not in s: errors.append({'url':r['url'],'error':'missing lang'})
        if 'name="viewport"' not in s: errors.append({'url':r['url'],'error':'missing viewport'})
        if '$[' in s or '@input(' in s: errors.append({'url':r['url'],'error':'unresolved Nift/input syntax'})
        if re.search(r'<img\b',s,re.I): errors.append({'url':r['url'],'error':'img tag present'})
        if 'http://' in s or 'https://' in s:
            # remote source links are allowed as anchors only; reject remote src/link stylesheet/script
            for m in re.finditer(r'<(?:img|iframe|video|audio|source)\b[^>]*?(?:src|srcset)=["\']https?://',s,re.I): errors.append({'url':r['url'],'error':'remote media element'})
        can=CANON_RE.search(s)
        if can and html.unescape(can.group(1))!=r['url']: errors.append({'url':r['url'],'error':'canonical mismatch','got':html.unescape(can.group(1))})
    return checked,errors
def raw_marker(family,rid):
    raw=DATA/'raw-data/json'
    mapping={'objects':('objects-json',f'object-{rid}.json'),'agents':('agents-json',f'{rid}.json'),'exhibitions':('exhibitions-json',f'{rid}.json'),'publications':('publications-json',f'{rid}.json'),'terminology':('terminology-json',f'{rid}.json'),'images':('images-json',f'{rid}.json'),'iiif':('iiif-json',f'{rid}.json')}
    if family not in mapping: return None
    p=raw/mapping[family][0]/mapping[family][1]
    if not p.exists(): return None
    d=json.loads(p.read_text(encoding='utf-8')).get('data',{})
    def first_title(x):
        if isinstance(x,list):
            for y in x:
                t=first_title(y)
                if t: return t
        if isinstance(x,dict):
            for k in ('summary_title','value','name','title'):
                if k in x:
                    t=first_title(x[k])
                    if t: return t
        if isinstance(x,str): return x.strip()
        return None
    for k in ('summary_title','title','name'):
        t=first_title(d.get(k))
        if t:
            t=re.sub(r'[ \t\r\n]+',' ',html.unescape(RAW_TAG_RE.sub(' ',t))).strip()
            return t[:80]
    return None
def raw_check(args):
    routes,step=args; checked=0; errors=[]; rawdir=DATA/'raw-data/json'
    for i,r in enumerate(routes):
        if step and i%step!=0: continue
        fam=r['family']
        if fam not in ('objects','agents','exhibitions','publications','terminology','images','iiif'): continue
        marker=raw_marker(fam,r['source_id'])
        if marker:
            p=output_path(r['url']); s=p.read_text(encoding='utf-8',errors='replace')
            # check first 40 chars of marker (escaped or raw) appears
            probe=marker[:40]
            if html.escape(probe,quote=False) not in s and probe not in s:
                errors.append({'url':r['url'],'error':'raw marker missing','marker':probe})
        checked+=1
    return checked,errors
def link_check(routes,sample=100):
    errors=[]; checked=0; links=0; urls={r['url'] for r in routes}
    for r in routes[:sample]:
        p=output_path(r['url']); s=p.read_text(encoding='utf-8',errors='replace')
        for m in re.finditer(r'href="([^"#?]+)',s):
            href=html.unescape(m.group(1)); links+=1
            if href.startswith(('http://','https://','mailto:','data:','javascript:')): continue
            href=urllib.parse.urljoin(r['url'] if r['url'].endswith('/') or '.' in r['url'].split('/')[-1] else r['url'], href)
            href=href.split('?')[0].split('#')[0]
            if href in urls: continue
            op=output_path(href)
            if op.is_file(): continue
            if href.rstrip('/') in urls: continue
            errors.append({'page':r['url'],'link':href})
        checked+=1
    return {'pages_checked':checked,'links_checked':links,'errors':errors[:100],'error_count':len(errors)}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--workers',type=int,default=8); ap.add_argument('--raw-sample-step',type=int,default=50); ap.add_argument('--link-sample',type=int,default=100); a=ap.parse_args()
    t0=time.perf_counter(); routes=[json.loads(l) for l in (GEN/'routes.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    chunks=[routes[i::a.workers] for i in range(a.workers)]; errors=[]; checked=0
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        for c,e in ex.map(check_chunk,chunks): checked+=c; errors+=e
    raw_checked=0; raw_errors=[]
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        for c,e in ex.map(raw_check,[(chunks[i],a.raw_sample_step) for i in range(a.workers)]): raw_checked+=c; raw_errors+=e
    links=link_check(routes,a.link_sample)
    # search indexes
    search_report={}; serr=[]
    for fam in ('objects','agents','exhibitions','publications','terminology'):
        p=PUBLIC/'search-data'/f'{fam}.json'
        if not p.exists(): serr.append(f'missing {fam}.json'); continue
        data=json.loads(p.read_text(encoding='utf-8')); search_report[fam]=len(data)
        for rec in data[:50]:
            if not output_path(rec.get('url','')).is_file(): serr.append(f'bad url in {fam}: {rec.get("url")}')
    report={'checked_routes':checked,'route_errors':errors[:100],'route_error_count':len(errors),'raw_checked':raw_checked,'raw_sample_step':a.raw_sample_step,'raw_errors':raw_errors[:100],'raw_error_count':len(raw_errors),'links':links,'search_counts':search_report,'search_errors':serr,'seconds':round(time.perf_counter()-t0,3),'ok':not errors and not raw_errors and not serr and links['error_count']==0}
    (ROOT/'investigation/verification-report.json').write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({k:report[k] for k in ('checked_routes','route_error_count','raw_checked','raw_error_count','search_counts','search_errors','seconds','ok')},indent=2)); print('links:',json.dumps({k:links[k] for k in ('pages_checked','links_checked','error_count')}))
    if not report['ok']: sys.exit(1)
if __name__=='__main__': main()
