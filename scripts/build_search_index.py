#!/usr/bin/env python3
"""Build compact static browser indexes from prepared JSONL search sources."""
from __future__ import annotations
import argparse, json, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/"generated/search"; OUT=ROOT/"public/search-data"
FAMILIES=["objects","agents","exhibitions","publications","terminology"]
def build(families=None):
    t0=time.perf_counter(); OUT.mkdir(parents=True,exist_ok=True); counts={}; bytes_total=0
    for fam in (families or FAMILIES):
        src=SRC/f"{fam}.jsonl"
        if not src.exists(): continue
        records=[]
        with src.open(encoding='utf-8') as f:
            for line in f:
                line=line.strip()
                if line: records.append(json.loads(line))
        payload=json.dumps(records,ensure_ascii=False,separators=(',',':')).encode('utf-8')
        dest=OUT/f"{fam}.json"
        if not dest.exists() or dest.read_bytes()!=payload:
            tmp=dest.with_name(f".tmp_{fam}.json"); tmp.write_bytes(payload); tmp.replace(dest)
        counts[fam]=len(records); bytes_total+=len(payload)
    result={"families":counts,"records":sum(counts.values()),"bytes":bytes_total,"seconds":round(time.perf_counter()-t0,3)}
    (ROOT/"generated/search-index-report.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2)); return result
if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('--families',nargs='*'); a=ap.parse_args(); build(a.families)
