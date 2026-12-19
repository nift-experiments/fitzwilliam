# Bounded Laravel serving baseline

The upstream `fitz-collection-online` Laravel 9 application cannot be run faithfully without whitelisted Solr/Elastic, Axiell, Directus, Shopify and museum image services. We attempted the upstream application and instead reproduce a **bounded local Laravel 9.52.24 adapter** that uses the same public dataset, renders real Blade views through Laravel, and serves representative detail routes. It is generous to Laravel in one respect (local JSON reads instead of remote search APIs) and conservative in another (plain Blade layout, no image requests). Results are a serving comparison, not a claim about the museum's production deployment.

Modes:
- ordinary: Laravel + PHP-FPM + Nginx, no page cache (default Laravel middleware).
- full-page cache: same app with `FITZ_PAGE_CACHE=1`, caching rendered HTML under `storage/app/pagecache` and bypassing controller/Blade on hit.
- static: Nift-generated pages served directly by Nginx.

Routes implemented: `/`, `/id/object/{priref}`, `/id/agent/{id}`, `/id/exhibition/{id}`, `/id/publication/{id}`, `/id/terminology/{id}`, `/id/image/{id}`, `/id/image/iiif/{id}`. Search/listing pages are client-side in Nift and are not part of this bounded server-rendering baseline.
