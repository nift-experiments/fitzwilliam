# Known divergences and limitations

- **Private services unavailable:** upstream Laravel depends on whitelisted Solr/Elastic, Axiell, Directus, Shopify and image services; not reproduced. Laravel serving baseline is a bounded local Blade/PHP-FPM/Nginx adapter over local JSON.
- **Images:** no image binaries, thumbnails, IIIF tiles, remote viewers or remote images; metadata/source links only.
- **Dataset counts:** upstream README claims differ from actual pinned data; actual counts are used (267,125 objects; no makers-json).
- **Places/periods:** raw records preserved; scope notes, not individual routes in this scope.
- **Agent vs faithful:** agent uses compact keys/one template/array search; faithful uses rich contexts/7 templates. In this campaign agent still rendered slower/full-build 243.5 s vs 221.1 s and its steady no-op matched at ~7.4 s; differences are reported, not tuned away.
- **Optional content:** migrations omit content placeholder files; Nift treats missing content as empty only when `"optional-content": true`. Existing content files, if later added, remain authoritative at build time; creation of a content file after a build is outside the optional-content contract.
- **Cache thresholds:** large-project caches (page-info pack, directory snapshots, tracked registry cache, sidecar cache for few directories) activate at >=20k tracked pages; `NIFT_INFO_PACK_THRESHOLD` is a focused-test override. Small projects keep the exact v4.16 per-file paths. Corrupt/missing/mismatched caches fall back to authoritative info files; tracked/content edits are revalidated.
- **Nift release status:** core changes are a verified candidate branch (focused tests + migration full verification); full v4.17 cross-platform/sanitizer/release certification was not run, so no v4.17 release was cut.
- **Target gaps:** full build <150 s and complete pipeline <300 s missed; steady no-op <10 s met, stretch <5 s missed; incremental initial <15 s met, stretch <5 s missed. First post-idle no-op runs can take 9–12 s before cache warm-up.
- **Licences:** upstream collection-online metadata conflicting (GPL-3.0/MIT/AGPL); notices preserved, no relicensing.
