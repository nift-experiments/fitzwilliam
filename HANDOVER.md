# Handover — Fitzwilliam faithful migration (optimisation campaign)

## Current state
v4.17.0 official release published (tag `v4.17.0`, release commit `876002025adbd8357ebd438334e7baefe6485a13`). Optimised implementation and full-corpus verification/browser checks complete; local repos updated; Lab report updated; historical baseline preserved under `investigation/evidence/baseline-v416/`; earlier campaign evidence under `investigation/evidence/optimisation/`; v4.17 evidence under `investigation/evidence/optimisation-v417/`; summary `investigation/optimisation-results.json`.

## Requirements / notes
- Implementation uses the official Nift v4.17.0 release (Linux binary SHA-256 `063cdc33b2b61cc5c34002f0c6d7ae1a1f7e1fd0da43b9c0892796bca3fd1319`; archive SHA-256 `0b32879d364e063db5f387a818258b45903cd39b0c240245740eee7bb15ecc5d`). Linux release certification 27/27, release rehearsal `50568606871`, release run `50572414339`, GCC/Clang warnings, and ASan/UBSan cache hardening passed.
- Preparation is native Go; Go toolchain needed on first run. `scripts/prepare.py` builds `.build/prepare-go` automatically.
- Complete incremental publication: `python3 scripts/incremental_build.py --changed <raw-path>`; full build: `python3 scripts/build.py --cold`.
- No content placeholder files; `optional-content: true` in `.nift/config.json`. Contexts are metadata-only; no images/remote requests.
- Full render target <150 s and pipeline <250 s not met (245/271 s full; ~345/379 s pipeline); steady no-op 2.98/2.98 s (initial <4 s met, <2 s stretch not); edit complete 7.93 s, add 10.62 s, delete 9.07 s (faithful). Derived metadata 139 MiB and warm no-op RSS 272/270 MiB meet stretch targets. See `BENCHMARKS.md` for exact values and caveats.
- Evidence and Nift patch branch are in local repos; host is ephemeral and will be deleted at campaign close.
