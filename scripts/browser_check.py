#!/usr/bin/env python3
"""Browser verification with Playwright (desktop + mobile, no remote requests)."""
from __future__ import annotations
import argparse, json, sys, urllib.request, urllib.parse
from pathlib import Path
from playwright.sync_api import sync_playwright
ROUTES=['/','/search','/api','/id/object/10','/id/exhibition/','/id/publication/','/id/terminology/','/id/departments','/id/places/','/id/periods/']
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('base',nargs='?',default='http://127.0.0.1:8080'); ap.add_argument('--out',default='investigation/browser-check.json'); ap.add_argument('--shots',default='investigation/screenshots'); a=ap.parse_args()
    Path(a.shots).mkdir(parents=True,exist_ok=True)
    agent_route=None
    for line in Path('generated/routes.jsonl').read_text(encoding='utf-8').splitlines():
        try:
            r=json.loads(line)
            if r.get('family')=='agents': agent_route=r['url']; break
        except Exception: pass
    if agent_route: ROUTES.insert(4,agent_route)
    try:
        idx=json.loads(urllib.request.urlopen(a.base+'/search-data/objects.json',timeout=30).read())
        q=''
        for rec in idx:
            if rec.get('department'): q=rec['department']; break
        if not q:
            for rec in idx:
                for word in (rec.get('title') or '').split():
                    if len(word)>=4 and word.isalpha(): q=word; break
                if q: break
        if not q: q='the'
    except Exception: q='study'
    report={'base':a.base,'checked':[],'errors':[],'console_errors':[],'page_errors':[],'request_failures':[],'remote_requests':[],'screenshots':[],'search':{},'listing':{}}
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=['--no-sandbox'])
        for label,vp in [('desktop',{'width':1280,'height':900}),('mobile',{'width':390,'height':844})]:
            ctx=browser.new_context(viewport=vp); page=ctx.new_page()
            page.on('console',lambda m,l=label: report['console_errors'].append({'label':l,'text':m.text}) if m.type=='error' else None)
            page.on('pageerror',lambda e,l=label: report['page_errors'].append({'label':l,'text':str(e)}))
            page.on('requestfailed',lambda r,l=label: report['request_failures'].append({'label':l,'url':r.url,'error':r.failure}))
            page.on('request',lambda r,l=label: report['remote_requests'].append({'label':l,'url':r.url}) if r.url.split('/')[2]!=a.base.split('/')[2] else None)
            for route in ROUTES:
                try:
                    resp=page.goto(a.base+route,wait_until='networkidle')
                    info=page.evaluate("""() => ({title:document.title,h1:(document.querySelector('h1')||{}).textContent||'',lang:document.documentElement.lang,canonical:(document.querySelector('link[rel=canonical]')||{}).href||'',viewport:!!document.querySelector('meta[name=viewport]'),width:document.documentElement.scrollWidth,overflow:document.documentElement.scrollWidth>window.innerWidth+2})""")
                    rec={'route':route,'label':label,'viewport':vp,'status':resp.status if resp else None,**info}; report['checked'].append(rec)
                    if not resp or resp.status!=200: report['errors'].append({'route':route,'label':label,'error':f'HTTP {resp.status if resp else None}'})
                    if not info['h1'].strip(): report['errors'].append({'route':route,'label':label,'error':'missing h1'})
                    if not info['title']: report['errors'].append({'route':route,'label':label,'error':'missing title'})
                    if info['lang']!='en': report['errors'].append({'route':route,'label':label,'error':'bad lang'})
                    if not info['viewport']: report['errors'].append({'route':route,'label':label,'error':'missing viewport'})
                    if info['overflow']: report['errors'].append({'route':route,'label':label,'error':'horizontal overflow','width':info['width']})
                except Exception as e: report['errors'].append({'route':route,'label':label,'error':str(e)})
            try:
                page.goto(a.base+'/search?q='+urllib.parse.quote(q),wait_until='networkidle')
                page.wait_for_function("() => { const s=document.getElementById('search-status'); return s && /result/.test(s.textContent); }",timeout=30000)
                status=page.locator('#search-status').text_content(); count=page.locator('#results li').count(); first=page.locator('#results li a').first.text_content() if count else ''
                report['search'][label]={'status':status,'count':count,'first':first}
                if not count: report['errors'].append({'route':'/search?q='+q,'label':label,'error':'search returned no results'})
                if count>=25 and 'Page 1 of' not in (page.locator('#pagination').text_content() or ''): report['errors'].append({'route':'/search?q='+q,'label':label,'error':'pagination not rendered'})
                page.screenshot(path=f'{a.shots}/search-{label}.png',full_page=True); report['screenshots'].append(f'search-{label}.png')
            except Exception as e: report['errors'].append({'route':'/search','label':label,'error':'search: '+str(e)})
            try:
                page.goto(a.base+'/id/agent/',wait_until='networkidle')
                page.wait_for_function("() => { const s=document.getElementById('listing-status'); return s && /showing/.test(s.textContent); }",timeout=30000)
                status=page.locator('#listing-status').text_content(); count=page.locator('#listing-items li').count()
                nxt=page.locator('#listing-pagination button',has_text='Next'); has_next=nxt.is_enabled() if nxt.count() else False
                if has_next:
                    nxt.click(); page.wait_for_timeout(250)
                status2=page.locator('#listing-status').text_content()
                report['listing'][label]={'status':status,'count':count,'hasNext':has_next,'afterNext':status2}
                if not count: report['errors'].append({'route':'/id/agent/','label':label,'error':'listing empty'})
            except Exception as e: report['errors'].append({'route':'/id/agent/','label':label,'error':'listing: '+str(e)})
            try:
                page.goto(a.base+'/id/object/10',wait_until='networkidle'); page.screenshot(path=f'{a.shots}/object-{label}.png',full_page=True); report['screenshots'].append(f'object-{label}.png')
            except Exception: pass
            ctx.close()
        browser.close()
    report['ok']=not any(report[k] for k in ('errors','console_errors','page_errors','request_failures','remote_requests'))
    Path(a.out).parent.mkdir(parents=True,exist_ok=True); Path(a.out).write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'ok':report['ok'],'pages':len(report['checked']),'errors':report['errors'][:5],'console_errors':report['console_errors'][:3],'remote_requests':report['remote_requests'][:3],'search':report['search'],'listing':report['listing']},indent=2))
    sys.exit(0 if report['ok'] else 1)
if __name__=='__main__': main()
