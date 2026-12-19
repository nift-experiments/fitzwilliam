#!/usr/bin/env python3
"""Targeted verification for a change-set incremental publication."""
from __future__ import annotations
import argparse, html, json, os, re, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
FAMILY_DIR={'objects':'objects-json','agents':'agents-json','exhibitions':'exhibitions-json','publications':'publications-json','terminology':'terminology-json','images':'images-json','iiif':'iiif-json'}
def route_info(raw_path):
    p=Path(raw_path); fam_dir=p.parent.name; fam=next(k for k,v in FAMILY_DIR.items() if v==fam_dir)
    rid=p.stem; rid=rid[len('object-'):] if fam=='objects' and rid.startswith('object-') else rid
    url={'objects':'/id/object/','agents':'/id/agent/','exhibitions':'/id/exhibition/','publications':'/id/publication/','terminology':'/id/terminology/','images':'/id/image/','iiif':'/id/image/iiif/'}[fam]+rid
    name=url.lstrip('/')
    return fam,rid,name,url
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--changed',action='append',required=True); a=ap.parse_args()
    errors=[]; checked=[]
    meta=json.loads((ROOT/'generated/prepare-meta.json').read_text())
    routes_blob=(ROOT/'generated/routes.jsonl').read_bytes()
    routes_lines=routes_blob.count(b'\n')
    if routes_lines!=meta['total_routes']: errors.append({'error':'meta total_routes mismatch','meta':meta['total_routes'],'routes':routes_lines})
    tracked_blob=(ROOT/'.nift/tracked.json').read_bytes()
    ctx_root=ROOT/'generated/data/routes'
    for raw in a.changed:
        fam,rid,name,url=route_info(raw); exists=Path(raw).is_file()
        out=ROOT/'public'/(name+'.html'); ctx_file=ctx_root/(name+'.json'); info=ROOT/'.nift/public'/(name+'.info.json')
        rec={'url':url,'family':fam,'exists':exists}
        if exists:
            if not ctx_file.is_file(): errors.append({'url':url,'error':'missing context'})
            if not out.is_file(): errors.append({'url':url,'error':'missing output'})
            if not info.is_file(): errors.append({'url':url,'error':'missing page metadata'})
            if b'"name":"'+name.encode()+b'"' not in tracked_blob: errors.append({'url':url,'error':'missing tracked entry'})
            if ctx_file.is_file() and out.is_file():
                ctx=json.loads(ctx_file.read_text()); title=ctx.get('title') or ctx.get('t') or ''
                html_text=out.read_text(encoding='utf-8',errors='replace')
                if title and html.escape(title,quote=False) not in html_text and html.escape(title) not in html_text:
                    errors.append({'url':url,'error':'context title missing in output','title':title})
            if fam in ('objects','agents','exhibitions','publications','terminology'):
                needle=b'"'+url.encode()+b'"'
                if needle not in (ROOT/'generated/search'/f'{fam}.jsonl').read_bytes(): errors.append({'url':url,'error':'missing search source URL'})
                idx=ROOT/'public/search-data'/f'{fam}.json'
                if idx.is_file() and needle not in idx.read_bytes(): errors.append({'url':url,'error':'missing rebuilt search index URL'})
        else:
            if ctx_file.exists(): errors.append({'url':url,'error':'deleted context still present'})
            if out.exists(): errors.append({'url':url,'error':'deleted output still present'})
            if info.exists(): errors.append({'url':url,'error':'deleted page metadata still present'})
            needle=b'"'+url.encode()+b'"'
            if b'"name":"'+name.encode()+b'"' in tracked_blob: errors.append({'url':url,'error':'deleted route still tracked'})
            if needle in routes_blob: errors.append({'url':url,'error':'deleted route still registered'})
            if fam in ('objects','agents','exhibitions','publications','terminology'):
                if needle in (ROOT/'generated/search'/f'{fam}.jsonl').read_bytes(): errors.append({'url':url,'error':'deleted search source URL still present'})
                idx=ROOT/'public/search-data'/f'{fam}.json'
                if idx.is_file() and needle in idx.read_bytes(): errors.append({'url':url,'error':'deleted search index URL still present'})
        checked.append(rec)
    report={'changed':a.changed,'checked':checked,'errors':errors,'ok':not errors}
    (ROOT/'investigation/incremental-verification-report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'ok':report['ok'],'checked':len(checked),'errors':errors[:5]},indent=2))
    if errors: sys.exit(1)
if __name__=='__main__': main()
