# Concepts

> Shared domain vocabulary for this project — entities, named processes, and status concepts with project-specific meaning. Seeded with core domain vocabulary, then accretes as ce-compound and ce-compound-refresh process learnings; direct edits are fine. Glossary only, not a spec or catch-all.

## Marketplace collection

### Listing
A single pets4homes classified advert for a pet or litter. Identified by a stable platform ID and slug; carries publication time, price, category, location, and a reference to the seller who posted it.

### Seller
The user account behind one or more listings. Profile signals include registration time, last activity, active listing count, review count, identity verification status, and account type (individual vs business).

### SERP
The paginated search-results feed for a marketplace category (here, `sale/pets`). Each page returns a mix of regular and boosted listing stubs — not a strict chronological index.

### Boosted listing
A promoted advert that can appear high in SERP regardless of publication age. Must be included in crawl parsing and evaluated against the time window like any other stub.

## Crawl pipeline

### buildId
A Next.js deployment token embedded in JSON data URLs. Required for SERP and detail API paths; rotates when the site redeploys, invalidating previously cached URLs until rediscovered from HTML.

### Crawl window
The `--since` duration (e.g. 24h) defining which listing publication times are fetched and stored. Controls per-item filtering during crawl, not when pagination stops.

### Page range
In parallel mode, the contiguous SERP page numbers assigned to one worker. Each worker scans its range to `--max-pages` regardless of empty pages within the range.

### seen_ids
The cross-worker set of listing IDs already collected or present in the database. Prevents duplicate detail fetches and enables resume without re-downloading known listings.

## Export and filtering

### Filter criteria
Composable SQL conditions on stored listings and sellers — publication window, seller registration age, inactivity gap, max active listings, absence of reviews. Combined with AND logic for `filter` and `export` commands.

### Seller profile URL
The public pets4homes user page for a seller, derived from name slug plus platform user ID. Used for outreach export lists.

### exported_at
Optional timestamp on a seller record marking when their profile URL was included in an export batch. Preserved across re-crawls so outreach state is not reset.
