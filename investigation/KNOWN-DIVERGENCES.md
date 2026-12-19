# Known divergences and limitations

- **Private services unavailable:** upstream Laravel depends on whitelisted Solr/Elastic, Axiell, Directus, Shopify and image services. These are not reproduced. Search is a client-side static index, not upstream relevance-ranked server search.
- **Images:** no image binaries, thumbnails, IIIF tiles, remote viewers or remote images. Metadata and source links only.
- **Dataset counts:** upstream README claims differ from actual pinned data (for example 261,725 objects vs actual 267,125; no `makers-json`). Actual counts are used and documented.
- **Places/periods:** raw records exist (3,389 places; 1,582 periods) but are documented as scope notes, not published as individual pages in this scope.
- **Laravel baseline:** bounded local Laravel 9.52.24 Blade adapter over local JSON, not the live upstream application; detail/home routes only; no private services or upstream search facets.
- **Design:** faithful migration is museum-inspired and preserves record structure/fields, not a pixel clone of the live site; agent migration deliberately uses a leaner generic layout and compact contexts.
- **Nift scale behaviour:** v4.16.0 incremental/no-op build at 684k tracked pages takes ~50 s due to full state scan; adding/removing a tracked page changed hierarchy and triggered a full rebuild in the faithful test. Reported as measured, not hidden.
- **Upstream licence metadata conflicts:** collection-online LICENSE is GPL-3.0 while composer.json says MIT and README/CITATION mention AGPL-3.0; preserved notices and did not relicense.
