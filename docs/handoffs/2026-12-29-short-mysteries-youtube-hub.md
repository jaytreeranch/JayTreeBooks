# 2026-12-29 — Short Mysteries YouTube Hub, Homepage Showcase & Auto-Sync

- **Repository:** `jaytreeranch/JayTreeBooks`
- **Base commit (`origin/main`):** `61cd621aa636047d06a70799bc19135e5a1d18ff`
- **Feature branch:** `feat/micro-drama-youtube-hub-20261229` (isolated worktree `D:\JayTreeDev\JayTreeBooks-watch-hub-20261229`)
- **Production status:** Candidate branch only — NOT merged to `main`, NOT deployed live pending owner review and PR validation.

## Summary of Changes
1. **Homepage (`home-v2.html` via `scripts/build_sitewide_preview.py`):**
   - Added `#short-mysteries` showcase section featuring **The Hollow Bell · Season 1** (Animated · 20 one-minute episodes, Episodes 1–3 live now) with clickable vertical episode covers (`hbs-s1e01-cover.webp`, `hbs-s1e02-cover.webp`, `hbs-s1e03-cover.webp`), direct crimson **Watch Season 1 on YouTube** playlist CTA (`https://www.youtube.com/playlist?list=PLUlcKzRxeE-o`), **Subscribe on YouTube** CTA (`https://www.youtube.com/@JayTreeBooks?sub_confirmation=1`), and **Full Season & Episode Guide** link (`short-mysteries.html`).
   - Added 4-card **Upcoming Seasons — Realistic Live-Action Look** preview grid right on the homepage for *The Absconding*, *The Hollow Year*, *Second Draft*, and *The Correction* using realistic look-reference WebP stills (`images/short-mysteries/*-realistic.webp`, zero "micro drama" text on images), each linking to its anchor section on `short-mysteries.html`.
2. **Dedicated Hub Page (`short-mysteries.html`):**
   - Full Season 1 episode guide for *The Hollow Bell* (Episodes 1–3 statically rendered, Episodes 4–20 auto-synced via `short-mysteries.js` + `data/youtube-sync.json`), weekly drop tracker, explicit separation from `animated-series.html` (full-length animated mini-series), realistic live-action previews for all four upcoming 12-episode seasons, and AI disclosure note.
   - Registered in shared top navigation (`Short Mysteries`), footer navigation, sitewide search (`cinematic-site-v2.js`), `sitemap.xml`, `scripts/apply_social_previews.py` (with dedicated 1200×630 `images/social/previews/short-mysteries.jpg`), `scripts/qc_published_storefront.py`, `news-v2.html`, and `experiences-v2.html`.
3. **Prominent YouTube CTAs on Book Pages (`cinematic-site-v2.css` + `scripts/build_sitewide_preview.py`):**
   - Upgraded existing `Watch on YouTube` hero buttons (`a[data-track="trailer_youtube"]`), `.video-lite-fallback` links, and YouTube social pills with high-contrast crimson YouTube styling and play icon.
   - Added `#short-mystery-callout` on all five published novel pages (`books/the-hollow-bell.html`, `books/the-absconding.html`, `books/the-hollow-year.html`, `books/second-draft.html`, `books/the-correction.html`), keeping *The Hollow Bell* short series clearly separate from `#animated-mini-series`.
4. **Automatic YouTube Episode Sync (`scripts/sync_youtube_uploads.py`, `data/youtube-sync.json`, `short-mysteries.js`):**
   - Extended `sync_youtube_uploads.py` to detect `S# E#` / `Season # Episode #` uploads for all five shows, merge them into `data/youtube-sync.json` (`short_mysteries`) without losing older episodes past the 15-item RSS window, exclude vote videos (`S0Zp5Pm06zo`) and trailers, and prevent 2–3 minute realistic episodes from overwriting `books` trailer URLs.
   - Added `short-mysteries.js` progressive enhancement to automatically update episode counts, latest episode links, and newly published episode cards on `home-v2.html` and `short-mysteries.html`.

## Verification
- `python scripts/build_storefront_catalog.py --check`: **PASS**
- `python scripts/build_sitewide_preview.py --check`: **PASS** (36 pages validated, 0 out of sync)
- `python scripts/build_audiobook_details.py --check`: **PASS**
- `python scripts/apply_social_previews.py --check`: **PASS** (26 pages, 0 out of sync)
- `python scripts/build_merch_catalog.py --check`: **PASS** (14 product cards)
- `python -m unittest discover -s tests`: **PASS** (120/120 tests, including new `tests/test_short_mysteries.py`)
- `node --test tests/*.test.js tests/*.test.cjs`: **PASS** (83/83 tests)
- `python scripts/qc_published_storefront.py <simulated _site>`: **PASS**
- Live GitHub Pages deployment & live browser visual QC: **PENDING** owner review and PR merge.

## Rollback & Next Action
- **Next action:** Owner review (local preview or draft PR), run GitHub Actions PR validation (`Validate Reader Growth Site`), then merge to `main` only with owner approval and verify live `https://jaytreebooks.com/` and `https://jaytreebooks.com/short-mysteries.html`.
- **Rollback:** Revert this isolated feature branch/PR; no existing checkout, media delivery, or live `main` files were modified.
