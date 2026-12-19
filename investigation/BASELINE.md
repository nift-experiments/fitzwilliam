# Baseline and parity boundaries

## Pinned upstream

- `FitzwilliamMuseum/fitz-collection-online` @ `533c7649dad92ae3720f03705aaca4485fecb690` (Laravel 9 / PHP 8.1 collection front end; GPL-3.0).
- `FitzwilliamMuseum/fitz-main-website` @ `1837cc55605d7325b394829af605984746e45861`.
- `FitzwilliamMuseum/fitz-collection-raw-data` @ `067324b0bf1ae73b130a47ddfbd3a314b4ba7ccc` (CC0 metadata; 4.6 GB checkout).

Upstream README requires whitelisting for Solr, Axiell, Directus, Shopify and Elastic APIs. `composer install --dry-run` resolves dependencies (log in `evidence/upstream-composer-dryrun.log`), but runtime cannot be reproduced faithfully without those private services and credentials. We did not pretend otherwise.

## Route families reproduced

`/id/object/{priref}` (267,125), `/id/agent/{id}` (42,308), `/id/exhibition/{id}` (2,663), `/id/publication/{id}` (9,586), `/id/terminology/{id}` (128,922), `/id/image/{id}` (214,478), `/id/image/iiif/{id}` (19,346), plus home/search/API/listing/department routes (15). Raw places (3,389) and periods (1,582) are documented as scope notes rather than invented detail routes; no makers-json exists.

## Bounded Laravel baseline

`baseline/` installs Laravel 9.52.24 locally on the same host and serves representative detail routes from the same public raw JSON through Blade, PHP-FPM and Nginx. Modes: ordinary no-cache, full-page cache (`FITZ_PAGE_CACHE=1`), and Nift static served directly by Nginx. It is generous to Laravel in using local JSON reads rather than remote search APIs; it is bounded to detail/home routes and does not reproduce private services or full upstream search facets. Composer's security-advisory block was disabled only to install the historical Laravel 9 line for this local comparison; this is not a production recommendation.

## Parity contract

Both migrations must emit the same canonical route set, titles/meta/canonical URLs, record descriptions, object accession/department/maker/date/material/technique/measurement metadata, source links, rights notices and no image/remote-media elements. Verification checks every route and deterministic raw markers; Playwright checks desktop/mobile structure, search, pagination and no remote requests. Agent uses compact keys and a generic template but preserves the same core public record fields.
