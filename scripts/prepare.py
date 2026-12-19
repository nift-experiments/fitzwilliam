#!/usr/bin/env python3
"""Deterministic dataset normalisation and Nift route corpus preparation (faithful migration).

Reads the pinned public Fitzwilliam dataset and writes:
  generated/data/routes/<name>.json  sanitized context injected by Nift templates
  generated/search/<family>.jsonl     search source records
  generated/routes.jsonl              authoritative route registry
  content/<name>.html                 empty tracked placeholders (Nift renders pages)
  .nift/tracked.json                  Nift tracked registry
  investigation/route-inventory-summary.json
No generated HTML is written here; Nift renders every page from templates.
"""
from __future__ import annotations
import argparse, html, json, os, re, shutil, sys, time
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DATA_DIR=Path(os.environ.get("FITZ_DATA_DIR",ROOT/".data"))
RAW=DATA_DIR/"raw-data"/"json"
GEN=ROOT/"generated"; CTX=GEN/"data/routes"; SEARCH=GEN/"search"; CONTENT=ROOT/"content"; TRACKED=ROOT/".nift/tracked.json"; INV=ROOT/"investigation"
FAMILIES=["objects","agents","exhibitions","publications","terminology","images","iiif"]
TEMPLATES={"objects":"templates/object.html","agents":"templates/agent.html","exhibitions":"templates/exhibition.html","publications":"templates/publication.html","terminology":"templates/terminology.html","images":"templates/image.html","iiif":"templates/iiif.html"}
NOTICE="Unofficial Nift Labs migration experiment. Not affiliated with or endorsed by the Fitzwilliam Museum. Source metadata: Fitzwilliam Museum public collection dataset (CC0); no artwork or photograph images are redistributed."
TAG_RE=re.compile(r"</?(?:p|br|div|span|a|b|i|em|strong|ul|ol|li|h[1-6]|img|sub|sup|table|tr|td|th|blockquote|small|big|font|hr|style|script)(?:\s[^>]*)?/?>", re.I)
WS_RE=re.compile(r"\s+")
def dget(x,k):
    if not isinstance(x,dict): return {}
    v=x.get(k,{})
    return v if isinstance(v,dict) else {}
def clean(value):
    if value is None: return ""
    if isinstance(value,list):
        vals=[clean(x) for x in value]; return "; ".join(x for x in vals if x)
    if isinstance(value,dict):
        for k in ("value","summary_title","name","title","text","location"):
            if k in value: return clean(value[k])
        return ""
    s=html.unescape(TAG_RE.sub(" ",str(value)))
    return WS_RE.sub(" ",s).strip()
def first(value):
    if isinstance(value,list): return value[0] if value else None
    return value
def vals(value):
    if value is None: return []
    if isinstance(value,list): return value
    return [value]
def deep_refs(obj, kind):
    """Collect {id,title,role} references from nested dicts by apiURI/URI marker."""
    out=[]; seen=set()
    def walk(x):
        if isinstance(x,dict):
            uris=[]
            for k in ("apiURI","URI","uri"):
                uris += [clean(v) for v in vals(x.get(k))]
            uris.append(clean(x.get("location")))
            markers=(f"/{kind}/", f"/id/{kind}/", f"/{kind}s/", f"/api/v1/{kind}s/", f"/terminology/{kind}-")
            if any(m in u for u in uris for m in markers):
                rid=""
                for k in ("id","term","agent","exhibition","publication","media","object"):
                    if x.get(k): rid=clean(first(x[k])); break
                if not rid:
                    for u in uris:
                        m=re.search(rf"/{kind}/([^/?#]+)",u)
                        if m: rid=m.group(1); break
                title=clean(x.get("summary_title") or x.get("name") or x.get("title"))
                if rid and (rid,title) not in seen:
                    seen.add((rid,title)); out.append({"id":rid,"title":title or rid,"role":clean(first(x.get("role"))) if x.get("role") else ""})
            for v in x.values(): walk(v)
        elif isinstance(x,list):
            for v in x: walk(v)
    walk(obj); return out
def find_values(obj, keys):
    out=[]
    def walk(x):
        if isinstance(x,dict):
            for k,v in x.items():
                if k in keys and v not in (None,"",[],{}): out.append(v)
                walk(v)
        elif isinstance(x,list):
            for v in x: walk(v)
    walk(obj); return out
def write_json(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    raw=json.dumps(data,ensure_ascii=False,separators=(",",":")).encode()
    if path.exists() and path.read_bytes()==raw: return False
    tmp=path.with_name(f".tmp_{os.getpid()}")
    tmp.write_bytes(raw); tmp.replace(path); return True
def write_text(path,text):
    path.parent.mkdir(parents=True,exist_ok=True)
    raw=text.encode()
    if path.exists() and path.read_bytes()==raw: return False
    tmp=path.with_name(f".tmp_{os.getpid()}")
    tmp.write_bytes(raw); tmp.replace(path); return True
def add_route(routes,tracked,name,title,template,family,url,context,search_line=None,search_family=None):
    write_json(CTX/(name+".json"),context)
    write_text(CONTENT/(name+".html"),"")
    routes.append({"name":name,"url":url,"family":family,"template":template,"source_id":context.get("source_id")})
    tracked.append({"name":name,"title":title,"template":template})
    if search_line is not None and search_family:
        sf=SEARCH/f"{search_family}.jsonl"; sf.parent.mkdir(parents=True,exist_ok=True)
        with sf.open('a',encoding='utf-8') as f: f.write(json.dumps(search_line,ensure_ascii=False,separators=(',',':'))+'\n')
def load_data(path):
    return json.loads(path.read_text(encoding='utf-8')).get('data',{})
def object_context(d, priref):
    title=clean(first(find_values(d,{"title"})) or d.get("summary_title")) or f"Object {priref}"
    title_value=clean(first(d.get("title") or []).get("value")) if d.get("title") and isinstance(first(d.get("title")),dict) and isinstance(first(d.get("title")).get("value"),(str,list)) else title
    if isinstance(first(d.get("title")),dict) and isinstance(first(d.get("title")).get("value"),list): title_value=clean(first(d.get("title"))["value"])
    title=title_value or title
    access=""
    for ident in vals(d.get("identifier")):
        if isinstance(ident,dict) and (ident.get("accession_number") or ident.get("priref")):
            if ident.get("accession_number"): access=clean(first(ident["accession_number"])); break
            if ident.get("type") and "accession" in clean(ident.get("type")).lower(): access=clean(ident.get("value")); break
    dept=clean(first(d.get("department") or [])) or clean(d.get("department"))
    if not dept:
        for x in vals(d.get("department")):
            if isinstance(x,dict): dept=clean(x.get("value") or x.get("summary_title")); break
    object_type=""
    for x in vals(d.get("summary") or d.get("name")):
        if isinstance(x,dict) and x.get("summary_title"): object_type=clean(first(x["summary_title"])); break
    makers=[]
    for m in deep_refs(dget(dget(dget(d,"lifecycle"),"creation"),"maker"), "agent"):
        if m["id"].startswith("agent-") or "maker" in m.get("role",""):
            makers.append(m)
    if not makers:
        for m in deep_refs(dget(dget(dget(d,"lifecycle"),"creation"),"maker"), "terminology"):
            makers.append(m)
    maker_display=", ".join(m["title"] for m in makers if m["title"])[:500]
    date=""
    for x in vals(dget(dget(dget(d,"lifecycle"),"creation"),"date")):
        if isinstance(x,dict):
            date=clean(x.get("value") or x.get("earliest") or x.get("latest"));
            if date: break
    if not date:
        for x in find_values(d,{"date"}):
            date=clean(x)
            if date: break
    descriptions=[clean(x.get("value") if isinstance(x,dict) else x) for x in vals(d.get("description"))]
    descriptions=[x for x in descriptions if x]
    notes=[f"{clean(x.get('type'))}: {clean(x.get('value'))}" for x in vals(d.get("note")) if isinstance(x,dict)]
    materials=[]; techniques=[]; measurements=[]; components=[]
    for comp in vals(d.get("component")):
        if isinstance(comp,dict):
            name=clean(comp.get("name"))
            mats=[clean(first(m.get("summary_title"))) for m in vals(comp.get("materials")) if isinstance(m,dict)]
            if name or mats: components.append({"name":name,"materials":[m for m in mats if m]})
            materials += [m for m in mats if m]
    for x in vals(d.get("techniques")):
        if isinstance(x,dict) and x.get("summary_title"): techniques.append(clean(first(x["summary_title"])))
    mraw=d.get("measurements")
    mlist=[]
    if isinstance(mraw,dict):
        for dim in vals(mraw.get("dimensions")):
            if isinstance(dim,dict): measurements.append({"type":clean(dim.get("dimension")),"value":clean(dim.get("value")),"units":clean(dim.get("units"))})
    else:
        mlist=vals(mraw)
    for x in mlist:
        if isinstance(x,dict):
            if x.get("dimensions"):
                for dim in vals(x.get("dimensions")):
                    if isinstance(dim,dict): measurements.append({"type":clean(dim.get("dimension")),"value":clean(dim.get("value")),"units":clean(dim.get("units"))})
            else: measurements.append({"type":clean(x.get("type")),"value":clean(x.get("value")),"units":clean(x.get("units"))})
    mm=vals(d.get("multimedia")); image_summary=[]
    for m in mm[:8]:
        if isinstance(m,dict):
            orig=m.get("original") or m.get("large") or m.get("preview") or {}
            dims={}
            for dd in vals(dget(orig,"measurements").get("dimensions")):
                if isinstance(dd,dict): dims[clean(dd.get("dimension"))]=clean(dd.get("value"))
            image_summary.append({"format":clean(first(orig.get("format"))),"width":dims.get("width",""),"height":dims.get("height",""),"has_preview":bool(m.get("preview"))})
    ctx={"family":"object","source_id":f"object-{priref}","id":str(priref),"url":f"/id/object/{priref}","title":title,"meta_title":title,"meta_description":(descriptions[0][:240] if descriptions else f"Fitzwilliam Museum object {access or priref}: {title}"),"accession_number":access,"department":dept,"object_type":object_type,"makers":makers,"maker_display":maker_display,"date":date,"materials":materials,"techniques":techniques,"components":components,"measurements":measurements,"description":descriptions,"notes":notes,"images":image_summary,"image_count":len(mm),"source_uri":clean(first(d.get("URI"))) or f"https://data.fitzmuseum.cam.ac.uk/id/object/{priref}","notice":NOTICE,"license":"Metadata CC0; image binaries not redistributed; rights per source record."}
    search={"id":str(priref),"title":title,"accession":access,"department":dept,"url":ctx["url"],"family":"object"}
    return ctx,search
def agent_context(d,id):
    title=clean(d.get("summary_title") or first(find_values(d,{"name"})) or d.get("name")) or id
    name_vals=[]
    for x in vals(d.get("name")):
        if isinstance(x,dict) and x.get("value"): name_vals.append(clean(x["value"]))
    desc=[clean(x.get("value") if isinstance(x,dict) else x) for x in vals(d.get("description") or d.get("biography"))]
    desc=[x for x in desc if x]
    ctx={"family":"agent","source_id":id,"id":id,"url":f"/id/agent/{id}","title":title,"meta_title":title,"meta_description":(desc[0][:240] if desc else f"Fitzwilliam Museum agent record: {title}"),"names":name_vals,"description":desc,"source_uri":clean(first(d.get("URI"))) or f"https://data.fitzmuseum.cam.ac.uk/id/agent/{id}","notice":NOTICE,"license":"Metadata CC0."}
    return ctx,{"id":id,"title":title,"url":ctx["url"],"family":"agent"}
def exhibition_context(d,id):
    title=clean(d.get("summary_title") or first(find_values(d,{"title"}))) or id
    venues=[]
    for v in vals(d.get("venues")):
        if isinstance(v,dict):
            dates=[]
            for dd in vals(dget(v,"dates").get("date")):
                if isinstance(dd,dict): dates.append(clean(dd.get("from",{}).get("value") or dd.get("earliest") or dd.get("value")))
            venues.append({"name":clean(v.get("summary_title")),"dates":[x for x in dates if x]})
    desc=[clean(x.get("value") if isinstance(x,dict) else x) for x in vals(d.get("description"))]
    desc=[x for x in desc if x]
    ctx={"family":"exhibition","source_id":id,"id":id,"url":f"/id/exhibition/{id}","title":title,"meta_title":title,"meta_description":(desc[0][:240] if desc else f"Fitzwilliam Museum exhibition: {title}"),"venues":venues,"description":desc,"source_uri":clean(first(d.get("URI"))) or f"https://data.fitzmuseum.cam.ac.uk/id/exhibition/{id}","notice":NOTICE,"license":"Metadata CC0."}
    return ctx,{"id":id,"title":title,"url":ctx["url"],"family":"exhibition"}
def publication_context(d,id):
    title=clean(d.get("summary_title") or first(find_values(d,{"title"}))) or id
    dates=[]; places=[]
    for p in vals(dget(dget(d,"lifecycle"),"publication")):
        if isinstance(p,dict):
            for dd in vals(p.get("date")):
                if isinstance(dd,dict): dates.append(clean(dd.get("value") or dd.get("earliest") or dd.get("latest")))
            for pl in vals(p.get("place")):
                if isinstance(pl,dict): places.append(clean(pl.get("summary_title") or pl.get("name")))
    desc=[clean(x.get("value") if isinstance(x,dict) else x) for x in vals(d.get("description"))]
    desc=[x for x in desc if x]
    ctx={"family":"publication","source_id":id,"id":id,"url":f"/id/publication/{id}","title":title,"meta_title":title,"meta_description":(desc[0][:240] if desc else f"Fitzwilliam Museum publication: {title}"),"dates":[x for x in dates if x],"places":[x for x in places if x],"description":desc,"source_uri":clean(first(d.get("URI"))) or f"https://data.fitzmuseum.cam.ac.uk/id/publication/{id}","notice":NOTICE,"license":"Metadata CC0."}
    return ctx,{"id":id,"title":title,"url":ctx["url"],"family":"publication"}
def terminology_context(d,id):
    title=clean(d.get("summary_title") or first(find_values(d,{"name"}))) or id
    desc=[clean(x.get("value") if isinstance(x,dict) else x) for x in vals(d.get("description") or d.get("note"))]
    desc=[x for x in desc if x]
    related=[]
    for k in ("parent","equivalent","related"):
        for x in vals(d.get(k)):
            if isinstance(x,dict):
                related.append({"id":clean(first(dget(x,"admin").get("id"))) if isinstance(x.get("admin"),dict) else "","title":clean(x.get("summary_title") or x.get("name"))})
    ctx={"family":"terminology","source_id":id,"id":id,"url":f"/id/terminology/{id}","title":title,"meta_title":title,"meta_description":(desc[0][:240] if desc else f"Fitzwilliam Museum terminology record: {title}"),"description":desc,"related":[r for r in related if r["title"]],"source_uri":clean(first(d.get("URI"))) or f"https://data.fitzmuseum.cam.ac.uk/id/terminology/{id}","notice":NOTICE,"license":"Metadata CC0."}
    return ctx,{"id":id,"title":title,"url":ctx["url"],"family":"terminology"}
def image_context(d,id):
    obj=d.get("objects") if isinstance(d.get("objects"),dict) else {}
    title=clean(obj.get("summary_title") or first(find_values(d,{"summary_title"}))) or id
    obj_id=clean(first(obj.get("id"))) if obj else ""
    images=d.get("images") if isinstance(d.get("images"),dict) else {}
    meta={}
    for k in ("preview","original","large"):
        v=images.get(k)
        if isinstance(v,dict):
            dims={}
            for dd in vals(dget(v,"measurements").get("dimensions")):
                if isinstance(dd,dict): dims[clean(dd.get("dimension"))]=clean(dd.get("value"))
            meta[k]={"format":clean(first(v.get("format"))),"width":dims.get("width",""),"height":dims.get("height","")}
    ctx={"family":"image","source_id":id,"id":id,"url":f"/id/image/{id}","title":title,"meta_title":title,"meta_description":f"Fitzwilliam Museum image metadata record {id} for {title}. Image binary is not redistributed.","object_id":obj_id,"images_metadata":meta,"source_uri":clean(first(d.get("uri"))) or f"https://data.fitzmuseum.cam.ac.uk/id/image/{id}","notice":NOTICE,"license":"Image metadata CC0; image binaries are not redistributed and remote images are not requested."}
    return ctx,{"id":id,"title":title,"url":ctx["url"],"family":"image"}
def iiif_context(d,id):
    obj=d.get("objects") if isinstance(d.get("objects"),dict) else {}
    title=clean(obj.get("summary_title") or first(find_values(d,{"summary_title"}))) or id
    obj_id=clean(first(obj.get("id"))) if obj else ""
    ctx={"family":"iiif","source_id":id,"id":id,"url":f"/id/image/iiif/{id}","title":title,"meta_title":title,"meta_description":f"Fitzwilliam Museum IIIF metadata record {id} for {title}. No image binary or remote viewer is embedded.","object_id":obj_id,"manifest_uri":clean(first(d.get("manifestURI"))),"metadata_uri":clean(first(d.get("iiifMetadata"))),"source_uri":clean(first(d.get("apiURI"))) or f"https://data.fitzmuseum.cam.ac.uk/id/image/iiif/{id}","notice":NOTICE,"license":"IIIF metadata CC0; image binaries not redistributed; manifest links are informational only."}
    return ctx,{"id":id,"title":title,"url":ctx["url"],"family":"iiif"}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--force',action='store_true'); ap.add_argument('--families',nargs='*',default=FAMILIES); ap.add_argument('--limit-per-family',type=int,default=0); ap.add_argument('--limit-objects',type=int,default=0); a=ap.parse_args()
    t0=time.perf_counter(); GEN.mkdir(exist_ok=True); SEARCH.mkdir(parents=True,exist_ok=True)
    if a.force:
        for p in (GEN,CONTENT):
            if p.exists(): shutil.rmtree(p)
    CTX.mkdir(parents=True,exist_ok=True); SEARCH.mkdir(parents=True,exist_ok=True); CONTENT.mkdir(parents=True,exist_ok=True)
    routes=[]; tracked=[]; counts=Counter(); departments=Counter(); changed=0
    for fam in a.families:
        d=RAW/f"{fam}-json"
        if not d.exists(): continue
        files=sorted(d.glob('*.json'))
        lim=a.limit_objects if fam=='objects' and a.limit_objects else (a.limit_per_family or 0)
        if lim: files=files[:lim]
        for p in files:
            try: data=load_data(p)
            except Exception: continue
            stem=p.stem; src_id=clean(first(data.get('admin',{}).get('id'))) if isinstance(data.get('admin'),dict) else ""; src_id=src_id or stem
            if fam=='objects':
                pri=stem.replace('object-',''); ctx,search=object_context(data,pri); name=f"id/object/{pri}"; url=ctx["url"]; title=ctx["title"]; template=TEMPLATES[fam]
                if ctx["department"]: departments[ctx["department"]]+=1
                add_route(routes,tracked,name,title,template,fam,url,ctx,search,'objects')
            elif fam=='agents':
                rid=stem; ctx,search=agent_context(data,rid); add_route(routes,tracked,f"id/agent/{rid}",ctx["title"],TEMPLATES[fam],fam,ctx["url"],ctx,search,'agents')
            elif fam=='exhibitions':
                rid=stem; ctx,search=exhibition_context(data,rid); add_route(routes,tracked,f"id/exhibition/{rid}",ctx["title"],TEMPLATES[fam],fam,ctx["url"],ctx,search,'exhibitions')
            elif fam=='publications':
                rid=stem; ctx,search=publication_context(data,rid); add_route(routes,tracked,f"id/publication/{rid}",ctx["title"],TEMPLATES[fam],fam,ctx["url"],ctx,search,'publications')
            elif fam=='terminology':
                rid=stem; ctx,search=terminology_context(data,rid); add_route(routes,tracked,f"id/terminology/{rid}",ctx["title"],TEMPLATES[fam],fam,ctx["url"],ctx,search,'terminology')
            elif fam=='images':
                rid=stem; ctx,search=image_context(data,rid); add_route(routes,tracked,f"id/image/{rid}",ctx["title"],TEMPLATES[fam],fam,ctx["url"],ctx,None,None)
            elif fam=='iiif':
                rid=stem; ctx,search=iiif_context(data,rid); add_route(routes,tracked,f"id/image/iiif/{rid}",ctx["title"],TEMPLATES[fam],fam,ctx["url"],ctx,None,None)
            counts[fam]+=1
    # landing/index pages
    total_routes=len(routes)
    index_pages=[("index","Fitzwilliam Museum collection explorer","templates/index.html","/",None),("search","Search the collection","templates/search.html","/search",None),("api","Collection API and data notes","templates/api.html","/api",None),("id/agent/index","Agents","templates/listing.html","/id/agent/","/search-data/agents.json"),("id/exhibition/index","Exhibitions","templates/listing.html","/id/exhibition/","/search-data/exhibitions.json"),("id/publication/index","Publications","templates/listing.html","/id/publication/","/search-data/publications.json"),("id/terminology/index","Terminology","templates/listing.html","/id/terminology/","/search-data/terminology.json"),("id/places/index","Places","templates/places.html","/id/places/",None),("id/periods/index","Periods","templates/periods.html","/id/periods/",None),("id/departments","Departments","templates/departments.html","/id/departments",None)]
    dept_list=[{"name":d,"url":f"/id/departments/{i}"} for i,d in enumerate(sorted(departments),1)]
    for name,title,template,url,search_file in index_pages:
        ctx={"family":"index","name":name,"url":url,"title":title,"meta_title":title,"meta_description":f"Fitzwilliam Museum collection explorer — {title}","counts":dict(counts),"total_routes":total_routes,"departments":dept_list,"department_count":len(dept_list),"search_file":search_file,"notice":NOTICE,"license":"Metadata CC0; images not redistributed."}
        for k,v in counts.items(): ctx["count_"+k]=v
        add_route(routes,tracked,name,title,template,"index",url,ctx)
    for i,dept in enumerate(dept_list,1):
        dept_name=dept["name"]; name=f"id/departments/{i}"; url=f"/{name}"; title=dept_name
        ctx={"family":"department","name":name,"url":url,"title":dept_name,"meta_title":dept_name,"meta_description":f"Fitzwilliam Museum collection department: {dept_name}","department":dept_name,"notice":NOTICE}
        add_route(routes,tracked,name,title,"templates/department.html","department",url,ctx)
    # route registry & tracked
    with (GEN/"routes.jsonl").open('w',encoding='utf-8') as f:
        for r in routes: f.write(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n')
    TRACKED.parent.mkdir(parents=True,exist_ok=True)
    TRACKED.write_text(json.dumps({"tracked":tracked},ensure_ascii=False,separators=(',',':'))+"\n")
    summary={"dataset_commit":"067324b0bf1ae73b130a47ddfbd3a314b4ba7ccc","families":dict(counts),"canonical_routes":len(routes),"page_families":len(counts)+1,"departments":[x["name"] for x in dept_list],"index_routes":len(index_pages)+len(dept_list),"source":"FitzwilliamMuseum/fitz-collection-raw-data CC0 metadata","generated_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())}
    INV.mkdir(exist_ok=True); (INV/"route-inventory-summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    report={"seconds":round(time.perf_counter()-t0,3),"routes":len(routes),"families":dict(counts),"content_files":len(tracked),"search_source_bytes":sum(p.stat().st_size for p in SEARCH.glob('*.jsonl'))}
    (GEN/"prepare-report.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
if __name__=='__main__': main()
