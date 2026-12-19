#!/usr/bin/env python3
"""Pin and validate the public Fitzwilliam collection dataset (CC0 metadata).

Upstream source code is GPL-3.0 (see ATTRIBUTION.md); dataset metadata is CC0.
No image binaries are downloaded or redistributed.
"""
from __future__ import annotations
import argparse, hashlib, json, os, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DATA_DIR=Path(os.environ.get("FITZ_DATA_DIR", ROOT/".data"))
RAW=DATA_DIR/"raw-data"
DATASET_REPO="https://github.com/FitzwilliamMuseum/fitz-collection-raw-data.git"
DATASET_COMMIT="067324b0bf1ae73b130a47ddfbd3a314b4ba7ccc"
DATASET_DATE="2022-07-26"
UPSTREAM_COLLECTION_COMMIT="533c7649dad92ae3720f03705aaca4485fecb690"
UPSTREAM_MAIN_COMMIT="1837cc55605d7325b394829af605984746e45861"
EXPECTED_DIRS={
 "objects-json":267125,"agents-json":42308,"exhibitions-json":2663,
 "publications-json":9586,"terminology-json":128922,"images-json":214478,
 "iiif-json":19346,"places-json":3389,"periods-json":1582,
}
README_COUNTS={"objects":261725,"agents":42308,"exhibitions":2663,"makers":6000,"places":3726,"publications":10086,"images":214980,"iiif":19846}

def run(cmd, cwd=None):
    p=subprocess.run(cmd,cwd=cwd,capture_output=True,text=True)
    if p.returncode: raise RuntimeError(f"{cmd} failed: {p.stderr[-1000:]}")
    return p.stdout

def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''): h.update(b)
    return h.hexdigest()

def validate():
    if not RAW.exists(): raise SystemExit(f"raw dataset missing at {RAW}; run scripts/fetch_data.py")
    commit=run(["git","-C",str(RAW),"rev-parse","HEAD"]).strip()
    if commit!=DATASET_COMMIT: raise SystemExit(f"dataset commit mismatch: {commit} != {DATASET_COMMIT}")
    counts={}
    for d,expected in EXPECTED_DIRS.items():
        p=RAW/"json"/d
        if not p.exists(): raise SystemExit(f"missing dataset directory {p}")
        n=sum(1 for x in p.iterdir() if x.is_file() and x.suffix=='.json')
        counts[d]=n
        if n!=expected: raise SystemExit(f"dataset count mismatch {d}: {n} != {expected}")
    # verify licences/README present and record hashes
    files={}
    for rel in ["LICENSE.md","README.md","CITATION.cff","json"]:
        p=RAW/rel
        if not p.exists():
            if rel=="CITATION.cff": continue
            raise SystemExit(f"missing upstream file {rel}")
        if p.is_file(): files[rel]=sha(p)
    provenance={
      "dataset_repository":DATASET_REPO,"dataset_commit":DATASET_COMMIT,"dataset_date":DATASET_DATE,
      "dataset_license":"CC0-1.0 (LICENSE.md); metadata only; no image binaries",
      "collection_online_commit":UPSTREAM_COLLECTION_COMMIT,"main_website_commit":UPSTREAM_MAIN_COMMIT,
      "actual_counts":counts,"readme_claimed_counts":README_COUNTS,
      "count_differences":{k:counts[k+"-json"]-v for k,v in README_COUNTS.items() if k+"-json" in counts},
      "upstream_file_sha256":files,"validated_utc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
      "note":"Raw repository is read-only upstream input; migrations never modify it. Makers-json is absent; makers are relationships/agents in the collection data."
    }
    DATA_DIR.mkdir(exist_ok=True)
    (DATA_DIR/"provenance.json").write_text(json.dumps(provenance,indent=2)+"\n")
    (DATA_DIR/".validated").write_text(DATASET_COMMIT+"\n")
    print(json.dumps(provenance,indent=2))

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--validate-only',action='store_true'); a=ap.parse_args()
    DATA_DIR.mkdir(parents=True,exist_ok=True)
    if not RAW.exists():
        if a.validate_only: raise SystemExit(f"raw dataset missing at {RAW}")
        print("Cloning pinned public dataset (large; ~4.6 GB checkout)...",flush=True)
        run(["git","clone","--depth","1",DATASET_REPO,str(RAW)])
        # fetch exact pinned commit if HEAD differs
        head=run(["git","-C",str(RAW),"rev-parse","HEAD"]).strip()
        if head!=DATASET_COMMIT:
            run(["git","-C",str(RAW),"fetch","--depth","1","origin",DATASET_COMMIT])
            run(["git","-C",str(RAW),"checkout",DATASET_COMMIT])
    validate()
if __name__=='__main__': main()
