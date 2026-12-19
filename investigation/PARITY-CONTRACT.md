# Parity contract

1. Canonical route set equals the pinned dataset inventory: 684,443 routes (684,428 detail + 15 index/search/API/department routes).
2. Every detail page has a non-empty title, meta description, canonical URL, one `h1`, `lang=en`, viewport, and no unresolved Nift/input syntax.
3. Public record markers from raw JSON (titles, descriptions, accession/department/maker/date/material/measurement/source metadata) are preserved and sanitized; no raw HTML injection.
4. Image and IIIF routes preserve metadata only: no `<img>`, no remote image/viewer/media requests, no image binaries.
5. Attribution and rights notices appear on pages and in `ATTRIBUTION.md`, `NOTICE`, `licenses/`.
6. Search and listings are client-side over static indexes; result counts and pagination work on desktop and mobile.
7. Every route and sampled raw marker is verified independently; failures block publication.
8. Known boundaries (private CMS/search services, image rights, places/periods detail routes, bounded Laravel baseline) are documented rather than papered over.
