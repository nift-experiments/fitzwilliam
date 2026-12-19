# Handover — Fitzwilliam faithful migration (optimisation campaign)

## Current state
Optimised implementation, full-corpus verification and browser checks complete. Local repos updated; Lab report updated with before/after results; host `114227797` teardown after evidence/publication verification. Historical baseline preserved under `investigation/evidence/baseline-v416/`; new evidence under `investigation/evidence/optimisation/`; summary `investigation/optimisation-results.json`.

## Requirements / notes
- Implementation requires Nift v4.17 candidate (branch `perf/fitzwilliam-v417`, commit `4efd560f`, unreleased; build from source). Do not claim v4.17 release: full cross-platform/sanitizer certification was not performed.
- Preparation is native Go; Go toolchain needed on first run. `scripts/prepare.py` builds `.build/prepare-go` automatically.
- Complete incremental publication: `python3 scripts/incremental_build.py --changed <raw-path>`; full build: `python3 scripts/build.py --cold`.
- No content placeholder files; `optional-content: true` in `.nift/config.json`. Contexts are metadata-only; no images/remote requests.
- Full render target <150 s and pipeline <300 s not met; steady no-op ~7.4 s (initial target met, stretch not). See `BENCHMARKS.md` for exact values and caveats.
- Evidence and Nift patch branch are in local repos; host is ephemeral and will be deleted at campaign close.
