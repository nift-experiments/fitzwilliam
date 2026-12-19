# Handover — Fitzwilliam faithful migration

## Current state
Completed full-corpus migration, verification, browser checks, serving baseline comparison, incremental/recovery/watch/scaling benchmarks, evidence capture, and Lab report publication. Host `114205318` is deleted after publication verification; see campaign final report for cost.

## Run it
```sh
python3 scripts/fetch_data.py --validate-only
python3 scripts/build.py --cold
python3 scripts/verify.py --workers 8
python3 scripts/serve.py --port 8080
```
Set `NIFT_BIN` to the published v4.16.0 binary. Raw dataset is expected at `.data/raw-data` (or `FITZ_DATA_DIR`); symlink `/root/upstream/raw-data` on the campaign host.

## Key facts
- 684,443 canonical routes; actual counts in `investigation/ROUTES.md`; README count discrepancies documented.
- Evidence in `investigation/evidence/`; benchmark narrative in `investigation/BENCHMARKS.md`.
- Laravel baseline is bounded (`baseline/README.md`); upstream private services unavailable.
- Nift incremental/no-op at 684k routes ~53 s due to state scan; add/delete hierarchy rebuild observed (see benchmarks). Do not claim instant incremental updates at this scale.
- No image binaries/remote images; preserve upstream notices and CC0 metadata attribution.
- Host is ephemeral; all evidence is committed locally/pushed to GitHub and linked from the Lab report.
