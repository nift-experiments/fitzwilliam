# Fitzwilliam Museum collection — faithful Nift migration (optimisation campaign)

Independent, unofficial Nift Labs migration experiment. Not affiliated with or endorsed by the Fitzwilliam Museum. Public metadata only; no image binaries are redistributed and no remote images are requested.

This repository started as the correctness-certified v4.16 baseline (preserved in `investigation/evidence/baseline-v416/`) and now contains the performance-optimised implementation. The historical baseline used the published **Nift v4.16.0** executable; this version uses the official **Nift v4.18.0** release (`v4.18.0`, Linux binary SHA-256 `6e4b9421eda337f204544ba4cea11d361a80fed7645b82f4543cd6141855b9af`, archive `31be19c7abc02c75f756405999b91a3b93e3df85fac0832fe08d779f91e860ad`). Nift changes are documented in `docs/performance/fitzwilliam-v417-candidate.md` and `docs/evidence/release-4.17.0/` in the Nift repository.

## Architecture

- **Native Go preparation engine** (`scripts/prepare_go/main.go`, wrapped by `scripts/prepare.py`): parallel JSON extraction, compact contexts, route/tracked/search generation, and change-set incremental updates (`--changed PATH ...`). Go is required on first run; the binary is cached at `.build/prepare-go`.
- **Nift v4.17 candidate** templates and static assets. Large-project caches are enabled automatically at >=20k tracked pages: checksummed compact page-state cache, directory snapshots/listings, parallel simple tracked-registry parsing and registry cache, openat directory-fd cache, and `optional-content` mode.
- **No empty content placeholders**: `.nift/config.json` sets `"optional-content": true`, and preparation omits the 684k empty content files; templates execute `@content` and render metadata from contexts.
- **Incremental publication**: `scripts/incremental_build.py --changed <raw-file>` runs Go change-set preparation (context/search source/registry updates), Nift incremental build, incremental static search-index update, and targeted verification. Single edit, add-route and delete-route workflows are supported; additions/deletions update tracked/routes/index counts and remove deleted outputs/metadata.
- **Verification**: full route/raw/search/link verifier, incremental targeted verifier, and Playwright desktop/mobile browser checks. Historical serving comparison (bounded Laravel adapter vs static Nginx) remains in `benchmark/`/`baseline/` documentation and prior evidence; serving output remains static.

## Results (same Linode g6-dedicated-4, 4 dedicated vCPU / 8 GiB)

| Operation | Fresh v4.16 baseline (prior same-plan host) | v4.17.0 official (this host) | Historical published baseline |
| --- | ---: | ---: | ---: |
| Data preparation | 548.1 / 584.9 s | **96.9 / 106.1 s** | 451.5 / 505.3 s |
| Nift full build | 262.8 / 327.6 s | **245.3 / 271.1 s** | 240.8 / 272.5 s |
| Complete pipeline (prepare + Nift + search) | 819.8 / 921.6 s | **345.0 / 379.1 s** | ~700 / ~786 s |
| Warm no-op incremental | 67.4 / 66.2 s | **2.98 / 2.98 s** median (2.94–2.98 / 2.95–2.98 steady) | 53.4 s |
| Nift single-record edit | — | **7.93 s complete faithful** (Nift 4.92 s) | 55.9 / 57.0 s |
| Add individual route (complete pipeline) | — | **10.62 s faithful** | ~300 s |
| Delete individual route (complete pipeline) | — | **9.07 s faithful** | ~300 s |
| Warm no-op peak RSS | — | **272 / 270 MiB** | — |
| Derived metadata (`page-cache.bin` + `tracked-cache.bin`) | — | **139 MiB** (105 + 34) | — |
| Full verification | 63.8 / 55.3 s | 67.7 / 66.6 s (0 errors) | 0 errors |
| Browser check | — | 22 page checks each; 0 errors; 0 remote requests | 0 errors |

Values are faithful / agent. Full target assessment: preparation initial target (<120 s) met; full build initial (<150 s) and complete pipeline (<300 s) targets not met (remaining cost is per-page template parsing/rendering on four cores); steady warm no-op initial target (<10 s) met, stretch (<5 s) not met; single-record/add/delete complete-pipeline initial target (<15 s) met, stretch (<5 s) not met. See `investigation/optimisation-results.json` and `investigation/evidence/optimisation/` for raw logs and before/after details.

Fresh same-host comparison also showed Arte 57.7 s vs Fitzwilliam 67.4 s warm no-op on v4.16.0 (no superlinear scaling; the old 3.5 s Chicago figure was not reproduced). The candidate fixes the hierarchy invalidation bug: templates using intrinsic `page.name` no longer depend on hierarchy structure, so adding/removing unrelated pages does not rebuild all pages.

## Reproduce

```sh
# Build the Nift v4.17 candidate from the Nift repository:
# git checkout perf/fitzwilliam-v417 (4efd560f) && make -j
# export NIFT_BIN=/path/to/nift
export NIFT_BIN=/path/to/nift-v417-candidate
python3 scripts/fetch_data.py --validate-only
python3 scripts/prepare.py --force --workers 4
python3 scripts/build.py --cold                  # Nift build --all + static search index
python3 scripts/verify.py --workers 8
python3 scripts/serve.py --port 8080
python3 scripts/browser_check.py http://127.0.0.1:8080

# Incremental from a changed raw dataset file (copy/disposable path):
python3 scripts/incremental_build.py --changed /path/to/objects-json/object-10.json
```

`scripts/build.py` still validates the pinned dataset (about 6 s) before build; the complete-pipeline timings above exclude that validation, matching the historical timing definition. Nift configuration is `.nift/config.json` (`build-threads: -4` = 16 workers on 4 vCPUs; `optional-content: true`). The official Linux release archive is `nift-4.17.0-linux-x86_64.tar.gz` (SHA-256 `0b32879d364e063db5f387a818258b45903cd39b0c240245740eee7bb15ecc5d`).

## Repository layout

- `scripts/` — Go preparation engine, wrappers, build, incremental publication, search index, full/incremental verification, browser check, server.
- `templates/`, `public/assets/` — Nift source templates and static assets.
- `baseline/` — bounded Laravel 9.52.24 adapter and serving notes (private upstream services unavailable).
- `benchmarks/` — historical host benchmark harnesses (serving, scaling, update, etc.).
- `investigation/` — STATUS, BASELINE, PARITY-CONTRACT, KNOWN-DIVERGENCES, BENCHMARKS, ROUTES, `optimisation-results.json`, `evidence/optimisation/`, `evidence/baseline-v416/`, screenshots.
- `licenses/`, `ATTRIBUTION.md`, `NOTICE` — upstream notices and CC0 metadata attribution.
