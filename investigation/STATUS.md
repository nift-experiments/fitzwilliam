# Status

- Campaign: Fitzwilliam Museum public collection migration (faithful).
- Current state: **complete and verified** on the pinned public corpus; local full corpus built on Linode `114205318`, then evidence captured; host is deleted at campaign close.
- Canonical routes: 684,443; 0 verification errors; browser checks passed desktop + mobile with 0 console/remote-request errors.
- Nift: published v4.16.0 unmodified; full cold pipeline, incremental, recovery, watch, scaling and serving measurements recorded under `investigation/evidence/`.
- Known boundaries: private CMS/Solr/Elastic/API content unavailable; image binaries not redistributed; upstream README counts disagree with actual pinned dataset (actual counts recorded); bounded Laravel adapter used for serving comparison; Nift incremental scan/add-delete costs are reported honestly.
- Publication: both GitHub repositories, evidence and Lab report `/sites/fitzwilliam/` published; host deleted and cost accounted at close.
