# Attribution and rights

This is an independent, unofficial Nift Labs migration experiment. It is not affiliated with, sponsored by, or endorsed by the Fitzwilliam Museum or the University of Cambridge.

## Upstream inputs

- Collection application: `FitzwilliamMuseum/fitz-collection-online`, pinned commit `533c7649dad92ae3720f03705aaca4485fecb690` (2026-10-27). Code is GPL-3.0 (`licenses/fitz-collection-online-LICENSE-GPL3.txt`); the repository's `composer.json` says MIT and README/CITATION contain conflicting licence references (README says GPL-3.0, citation says AGPL-3.0). Notices are preserved; this migration does not relicense upstream code.
- Main website: `FitzwilliamMuseum/fitz-main-website`, pinned commit `1837cc55605d7325b394829af605984746e45861` (2026-11-06); GitHub metadata reports GPL-3.0.
- Raw collection dataset: `FitzwilliamMuseum/fitz-collection-raw-data`, pinned commit `067324b0bf1ae73b130a47ddfbd3a314b4ba7ccc` (2022-07-26). Metadata licence: CC0 1.0 (`licenses/fitz-collection-raw-data-LICENSE-CC0.md`). The raw repository is read-only upstream input and is never modified by these migrations.

## Actual pinned counts versus upstream README

The README advertises different figures (for example 261,725 objects and a `makers-json` family). The actual pinned checkout contains: objects 267,125; agents 42,308; exhibitions 2,663; publications 9,586; terminology 128,922; images 214,478; IIIF 19,346; places 3,389; periods 1,582. There is no `makers-json` directory; makers are relationships in object records. We record actual counts and do not manufacture a makers route family.

## Images and museum branding

No image binaries, thumbnails, IIIF tiles, remote image requests, remote viewers or museum logos/branding are reproduced. Image and IIIF routes preserve metadata only. Rights in artworks and photographs remain with their respective rights holders; CC0 covers the metadata, not necessarily underlying images. See the official collection site for authoritative records and image licensing.

## This repository

Experimental migration code and prose are provided under GPL-3.0 to remain compatible with the upstream application licence. Nift is used as an unmodified published v4.16.0 binary. Generated pages are experimental outputs, not official museum records.
