# Status

- Campaign: Fitzwilliam Museum public collection migration (faithful) — **performance optimisation campaign complete** for this iteration.
- Current implementation: Go preparation engine + Nift v4.17 candidate caches/optional-content (Nift branch `perf/fitzwilliam-v417`, commit `4efd560f`; **not released** pending full Nift certification).
- Canonical routes: 684,443; full verification 0 route/raw/search/link errors; Playwright 22 checks each, 0 errors, 0 remote requests.
- Optimised timings (same-host): prep 104.7/104.2 s; Nift full 221.1/243.5 s; complete pipeline ~328/349 s; steady warm no-op ~7.4/7.4 s; complete incremental edit 9.5/14.4 s; add 12.8/11.2 s; delete 11.7/11.6 s (faithful/agent).
- Historical published baseline preserved under `investigation/evidence/baseline-v416/`; new raw logs under `investigation/evidence/optimisation/`; summary `investigation/optimisation-results.json`.
- Remaining gaps: full build <150 s and complete pipeline <300 s targets not reached (template render/parse CPU bound); warm no-op stretch <5 s not reached; Nift v4.17 requires full cross-platform/sanitizer/release certification before publication.
- Publication: update GitHub repos, Lab report and Actions; host teardown/cost accounted at campaign close.
