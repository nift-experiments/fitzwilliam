# Fitzwilliam Museum collection — faithful Nift migration

Independent, unofficial Nift Labs migration experiment. Not affiliated with or endorsed by the Fitzwilliam Museum. Public metadata only; no image binaries are redistributed and no remote images are requested.

## Result

- Dataset: `FitzwilliamMuseum/fitz-collection-raw-data` @ `067324b0bf1ae73b130a47ddfbd3a314b4ba7ccc` (CC0 metadata).
- Canonical routes: **684,443** — 267,125 objects, 42,308 agents, 2,663 exhibitions, 9,586 publications, 128,922 terminology, 214,478 image-metadata, 19,346 IIIF-metadata, plus 10 index/search/API routes and 5 department routes.
- Nift: published **v4.16.0**, SHA-256 `12f96ac56cad7817286b8ae3b64db3cb793ddc37d516391aed3a4dbc4299896b`, unmodified.
- Verification: all 684,443 routes checked; 13,696 deterministic raw-record spot checks; 0 route/raw/search/link errors; Playwright desktop + mobile: 22 page checks, 0 errors, 0 remote requests.
- Faithful migration: seven distinct detail templates, rich sanitized contexts, explicit metadata sections, image placeholders, and object-shaped static search records. Preserves the upstream route families and public record fields in a museum-inspired accessible reading layout; it is not a pixel clone of the live website, which depends on private services and assets not in the public dataset.

## Reproduce

```sh
python3 scripts/fetch_data.py --validate-only   # or omit --validate-only to clone pinned dataset (~4.6 GB)
python3 scripts/prepare.py --force              # normalise raw JSON -> contexts/routes/search source
python3 scripts/build.py --cold                 # validate -> Nift build --all -> static search index
python3 scripts/verify.py --workers 8           # route/content/search checks
python3 scripts/serve.py --port 8080            # clean-URL local server
python3 scripts/browser_check.py http://127.0.0.1:8080
```

For direct Nift work: `NIFT_BIN=/path/to/nift python3 scripts/build.py --cold`; incremental `NIFT_BIN=... nift build`; Nift configuration is `.nift/config.json`.

## Measured on Linode g6-dedicated-4 (4 dedicated vCPU, 8 GiB, us-east, Ubuntu 24.04.5)

| Stage | Faithful | Agent |
| --- | ---: | ---: |
| Prepare (full, cold) | 451.5 s | 505.3 s |
| Nift `build --all` (full) | 240.8 s | 272.5 s |
| Static search index | 2.0 s | 1.5 s |
| Full pipeline (prepare + validate + Nift + search) | ~700 s | ~786 s |
| Peak RSS (prepare / Nift) | ~906 / ~995 MiB | ~895 / ~994 MiB |
| Incremental edit 1 / 10 / 100 records | ~55.9 / 51.5 / 51.2 s | ~57.0 / 54.2 / 52.7 s |
| Warm no-op `nift build` | ~53 s | ~53 s |
| Delete output + metadata recovery | ~49.8 s | ~53.3 s |
| Watch (`build --auto`) single edit | 97.1 s | 54.6 s |

Incremental times are dominated by Nift v4.16.0's full-corpus state scan at 684k tracked pages, not page rendering. Adding/removing a tracked page changed hierarchy and marked all 684,443 pages for rebuild in the faithful test (348 s track build, 310 s repair rebuild); see `investigation/BENCHMARKS.md`. These are honest limitations of this scale/version.

## Serving comparison

Bounded local Laravel 9.52.24 adapter (Blade + PHP-FPM + Nginx, local JSON reads) versus Nift static output via Nginx; `wrk`, 6 s runs, mixed workload over 12 representative routes:

| Target | Mixed c16 req/s | Object c16 req/s | Notes |
| --- | ---: | ---: | --- |
| Laravel ordinary (no page cache) | 369 | 376 | real Laravel/Blade, no-cache middleware |
| Laravel full-page cache (warm) | 941 | 933 | cached HTML, Laravel still boots |
| Nift faithful static | 50,224 | 53,107 | Nginx static |
| Nift agent static | 51,522 | 53,121 | Nginx static |

The upstream museum Laravel app requires whitelisted Solr/Elastic, Axiell, Directus, Shopify and image services; see `baseline/README.md`. This is a bounded serving comparison, not a claim about the museum's production deployment.

## Layout

- `scripts/` — fetch/validate, prepare, build, search index, verify, browser check, local server.
- `templates/`, `public/assets/` — source templates and browser assets.
- `baseline/` — bounded Laravel adapter, Nginx/PHP-FPM setup, benchmark scripts.
- `benchmarks/` — host core/update/scaling/serving benchmark harnesses.
- `investigation/` — STATUS, BASELINE, PARITY-CONTRACT, KNOWN-DIVERGENCES, BENCHMARKS, ROUTES and `evidence/` JSON/logs.
- `licenses/`, `ATTRIBUTION.md`, `NOTICE` — upstream notices and dataset rights.
