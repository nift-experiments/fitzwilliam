# Benchmarks — baseline and optimisation campaigns

## v4.18.0 official follow-up (fresh g6-standard-4 Ubuntu 26.04 host)

Official Nift **v4.18.0** Linux binary SHA-256 `6e4b9421eda337f204544ba4cea11d361a80fed7645b82f4543cd6141855b9af` (archive `31be19c7abc02c75f756405999b91a3b3e3df85fac0832fe08d779f91e860ad`). The v4.18 release follows the Artic reconciliation: it parallelises sidecar-cache validation on directory-heavy projects and refreshes only mismatched directory snapshots after atomic edits.

| Metric (684,443 pages) | Faithful | Agent-oriented |
| --- | ---: | ---: |
| Full build, fresh host | 143.6 s | 152.3 s |
| Full build range across host/writeback states | 87.7–169.6 s | 86.0–152.3 s |
| Steady warm no-op | 1.91 s | 1.96 s |
| Immediate post-full no-op | 7.08 s | 5.32 s |
| Warm no-op peak RSS | 272 MiB | 270 MiB |
| Derived caches | 139 MiB (105 + 34) | 139 MiB |

The v4.17.0 numbers above remain the controlled optimisation cohort; the v4.18 fresh-host favours steady incremental time and demonstrates that full-build wall time is sensitive to host/writeback state even with stable CPU times. Raw logs: `evidence/v418/`. The Artic historical discrepancy and directory-topology investigation are documented in the Nift report `docs/performance/artic-reconciliation-v4.18.0.md`; full build <100/<80 s and edit RSS <150 MiB targets remain open.
## v4.17.0 official release campaign (2026-12-20)

Host: Linode g6-dedicated-4, 4 dedicated vCPU / 8 GiB, AMD EPYC 7713 (`114250335`). Official Linux binary SHA-256 `063cdc33b2b61cc5c34002f0c6d7ae1a1f7e1fd0da43b9c0892796bca3fd1319` (archive `0b32879d364e063db5f387a818258b45903cd39b0c240245740eee7bb15ecc5d`), release `v4.17.0` commit `876002025adbd8357ebd438334e7baefe6485a13`.

| Operation | Faithful | Agent-oriented |
| --- | ---: | ---: |
| Preparation (Go full) | 96.90 s (internal 90.285 s) | 106.06 s (internal 105.131 s) |
| Nift full build (`build --all`) | 245.26 s | 271.08 s |
| Search index | 2.87 s | 1.92 s |
| Complete pipeline (excl. validation) | 345.03 s | 379.06 s |
| Warm no-op (3-run median) | 2.98 s (2.94–2.98) | 2.98 s steady (2.95–2.98; first post-full 6.96 s) |
| Warm no-op peak RSS | 272 MiB | 270 MiB |
| Single-record edit complete (with targeted verify) | 7.93 s (prep .544, Nift 4.923, search 1.799, verify .596) | — |
| Add route complete (skip verify) | 10.62 s (prep 1.983, Nift 6.615, search 1.951) | — |
| Delete route complete (skip verify) | 9.07 s (prep 1.783, Nift 5.573, search 1.644) | — |
| Derived metadata (`page-cache.bin` + `tracked-cache.bin`) | 139 MiB (105 + 34) | 139 MiB |
| Artic 166,512 full build (same host) | 199.31 s vs v4.16 195.19 s | 154.12 s vs v4.16 149.58 s |
| Artic warm no-op (same host) | 27.95 s vs v4.16 54.61 s | 27.07 s vs v4.16 51.01 s |

The Artic host is metadata-latency sensitive (many unique output/content directories): full build differences are within host variance, while no-op is roughly 2× faster than v4.16.0. Target assessment: derived metadata <150 MiB stretch met; no-op/edit memory <350 MiB stretch met; warm no-op <4 s initial met; <2 s no-op stretch, <6 s edit/add/delete, <150 s full and <250 s pipeline not met. See `evidence/optimisation-v417/` and `evidence/optimisation-v417/official/`.

All same-host measurements on Linode **g6-dedicated-4** (4 dedicated vCPU / 8 GiB, us-east, Ubuntu 24.04.5). Historical published evidence is in `evidence/baseline-v416/`; this campaign's raw logs/JSON are in `evidence/optimisation/`; machine-readable summary is `../optimisation-results.json`.

## Before / after

| Operation | Fresh v4.16 baseline faithful / agent | Optimised faithful / agent | Published prior baseline faithful / agent |
| --- | ---: | ---: | ---: |
| Prepare full | 548.06 / 584.85 s | 104.67 / 104.18 s (Go internal 98.9 / 103.4 s) | 451.5 / 505.3 s |
| Nift `build --all` | 262.79 / 327.62 s | 221.07 / 243.53 s | 240.8 / 272.5 s |
| Static search index | 2.57 / 1.70 s | 2.32 / 1.69 s | 2.0 / 1.5 s |
| Complete pipeline (prepare+Nift+search) | 819.81 / 921.58 s | **328.06 / 349.39 s** | ~700 / ~786 s |
| Warm no-op incremental | 67.42 / 66.17 s | **7.40 / 7.44 s steady** (ranges 7.40–10.55 / 7.44–12.32 s) | 53.4 s |
| Nift single-record edit | — | 7.62 / 12.02 s (complete 9.46 / 14.39 s) | 55.9 / 57.0 s |
| Nift add route / complete | — | 9.18 / 8.33 s Nift; 12.79 / 11.23 s complete | ~300+ s |
| Nift delete route / complete | — | 8.26 / 8.73 s Nift; 11.70 / 11.63 s complete | ~300+ s |
| Full verification | — | 63.78 / 55.32 s; 0 errors | 0 errors |
| Browser check | — | 22 checks each; 0 errors; 0 remote requests | 0 errors |

- Fresh baseline complete pipeline includes dataset validation (~6–7 s); optimised pipeline numbers exclude validation to compare stage totals; adding validation adds ~6 s.
- Nift full build used `build-threads: -4` (16 workers on 4 vCPUs) in both migrations.
- Prep peak RSS: ~508 MiB faithful / ~455 MiB agent. Nift full peak RSS: ~684 / ~684 MiB. Warm no-op RSS ~1.21 GiB (pack mmap + workers).
- Outputs: faithful 3.8 GB public / 2.8 GB generated; agent 2.7 GB public / 2.8 GB generated. Static search data 62.3 / 39.3 MB.
- Warm no-op stabilises after an initial page-cache warm-up; post-idle first runs were 9–12 s, steady runs ~7.4 s. Host cache state caused variance; raw logs are retained.

## Scaling and storage

- Prepared subset scaling from baseline campaign remains in `evidence/baseline-v416/`; full-corpus timing above is the primary 684k route measurement. The 99–105 s preparation and 221–244 s Nift render scale roughly linearly with prepared pages/routes, while no-op startup overhead is now bounded by one mmap'd metadata pack + directory snapshots rather than per-page metadata reads.
- New derived cache footprint per migration: `page-info.pack` 714/712 MiB, `tracked-cache.bin` 48/47 MiB, directory snapshot ~488 bytes, sidecar cache 465 bytes; `.nift/public` holds authoritative `.info.json` files plus these derived caches. All caches are created atomically/ignored safely if corrupt.

## Ambition assessment

- Preparation initial <120 s: **met** (stretch <60 s not met).
- Nift full build initial <150 s: **not met** (221/244 s); complete pipeline initial <300 s: **not met** (328/349 s). Remaining dominant cost is per-page template parsing/rendering on four cores; Go prep removed the previous preparation bottleneck.
- Warm no-op initial <10 s: **met on steady runs** (~7.4 s); stretch <5 s not met.
- Single-record / add / delete complete pipeline initial <15 s: **met** (9.5–14.4 s); stretch <5 s not met.
- No superlinear incremental scaling observed on the same host: Artic 166,512 pages = 57.7 s and Fitzwilliam 684,443 = 67.4 s with v4.16.0.

## Method notes

- Baseline v4.16: published unmodified binary `/opt/campaign/tools/nift` from `release-v4.16.0`, SHA-256 `12f96ac56cad7817286b8ae3b64db3cb793ddc37d516391aed3a4dbc4299896b`; fresh same-host run before optimisations.
- Candidate: Nift branch `perf/fitzwilliam-v417` commit `4efd560f` (unreleased; full v4.17 certification pending). Does not include the further Nift changes after commit? No—commit is the tested candidate; raw host binary built from that source.
- Incremental complete pipeline: changed raw record copy -> Go change-set normalization (contexts, search source, tracked/routes/index updates) -> Nift incremental build -> incremental static search-index update -> targeted verification; synthetic add/delete probe was removed after the test.
- Laravel serving baseline from the initial campaign remains bounded (local Blade/PHP-FPM/Nginx adapter; upstream private services unavailable); static serving has not been altered by this optimisation campaign.
- Historical published README count discrepancy remains: actual pinned counts are recorded in `ROUTES.md`; 267,125 objects, no makers-json.
