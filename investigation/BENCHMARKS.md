# Benchmarks and evidence

All measurements on Linode **g6-dedicated-4** (4 dedicated vCPU / 8 GiB, us-east, Ubuntu 24.04.5), Nift **v4.16.0** published binary unmodified. Raw JSON in `evidence/`.

## Full pipeline

| Stage | Faithful | Agent |
| --- | ---: | ---: |
| Dataset validation (counts/licence) | 6.0 s | 6.3 s |
| Prepare `--force` | 451.5 s (906 MiB RSS) | 505.3 s (895 MiB RSS) |
| Nift `build --all` | 240.8 s (995 MiB RSS) | 272.5 s (994 MiB RSS) |
| Search index | 2.0 s | 1.5 s |
| Full pipeline total | ~700 s | ~786 s |
| Published output size | 3.8 GB (2.8 GB generated contexts) | 2.7 GB (2.8 GB contexts) |
| Static search data | 60 MB (objects 41 MB) | 39 MB (objects 27 MB) |

Compact agent contexts did not make preprocessing or Nift rendering faster at full scale; template/context-shape and filesystem overhead dominate, and prepare performs extra formatting. This is a real result, not a tuned comparison.

## Scaling (prepared subsets; `--limit-per-family`)

| Limit per family | Routes | Faithful prepare / Nift / search | Agent prepare / Nift / search |
| ---: | ---: | --- | --- |
| 1,000 | 7,012 | 15.5 / 2.6 / 0.06 s | 13.9 / 2.9 / 0.05 s |
| 10,000 | 62,264 | 50.8 / 24.8 / 0.21 s | 48.5 / 25.9 / 0.16 s |
| 50,000 | 223,918 | 162.1 / 98.2 / 0.70 s | 159.6 / 105.2 / 0.51 s |
| Full | 684,443 | 451.5 / 240.8 / 2.0 s | 505.3 / 272.5 / 1.5 s |

## Incremental, recovery, development

| Case | Faithful | Agent |
| --- | ---: | ---: |
| Edit 1 record + `nift build` | 55.9 s | 57.0 s |
| Edit 10 records | 51.5 s | 54.2 s |
| Edit 100 records | 51.2 s | 52.7 s |
| Restore build after each test | 50.3–54.6 s | 52.5–56.5 s |
| Warm no-op `nift build` | ~53 s | 53.4 s |
| Recovery: delete output + `.info.json`, `nift build` | 49.8 s | 53.3 s |
| Search index rebuild | 2.0 s | 1.5 s |
| Watch `build --auto` single-edit latency | 97.1 s | 54.6 s |

**Add/delete finding (faithful full test):** adding a tracked page changed hierarchy and marked all 684,443 pages for rebuild; the track build took 348.1 s (probe failed because its context omitted a template field, so 684,443 of 684,444 built), and `nift rm` removed the probe but left all pages marked stale. A subsequent `nift build --all` rebuilt 684,443 pages in 310.4 s. Agent uses the same Nift version/config; this is a Nift hierarchy/state behaviour, not a template bug. Incremental edits are dominated by the ~53 s full-state scan at this corpus size; page rendering for 1–100 edits is a small fraction.

## Serving (bounded Laravel vs Nift static, wrk 6 s, 12-route mixed workload)

| Target | Mixed c16 req/s | Object c1 / c4 / c16 req/s |
| --- | ---: | --- |
| Laravel ordinary | 369 | 163 / 388 / 376 |
| Laravel full-page cache (warm) | 941 | 380 / 905 / 933 |
| Nift faithful static | 50,224 | 16,484 / 37,331 / 53,107 |
| Nift agent static | 51,522 | 17,053 / 38,911 / 53,121 |

Nginx served static files with `try_files`; Laravel ran through PHP-FPM 8.1 with real Blade rendering and local JSON reads. Full-page cache served warm HTML through Laravel (cache hit verified). Approximate mixed-workload ratio: Nift static is ~136× Laravel ordinary and ~53× Laravel full-page cache in this bounded setup. See `evidence/serving-bench.json` for all headers/status checks and raw wrk output.

## Reproduction

- Full pipeline: `python3 scripts/build.py --cold`
- Incremental/update/recovery: `python3 benchmarks/host_update_bench.py --name ... --out ...`
- Scaling: `python3 benchmarks/scaling_bench.py --sizes 1000 10000 50000`
- Serving: `python3 benchmarks/serving_bench.py` (requires Nginx configs and bounded Laravel app; see `baseline/README.md`).
