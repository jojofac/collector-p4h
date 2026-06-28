---
title: Pets4Homes SERP Crawl Prematurely Stopped on Date Window and Empty Pages
date: 2026-06-28
category: logic-errors
module: eparse
problem_type: logic_error
component: tooling
symptoms:
  - "Crawl stopped after page 1 collecting only ~6 listings when 700+ listings were expected within the --since window"
  - "Worker broke out of its page range on the first empty SERP page, skipping later pages after pagination gaps"
  - "Parallel workers under-collected listings because termination logic fired before max_pages was exhausted"
root_cause: logic_error
resolution_type: code_fix
severity: high
tags:
  - eparse
  - pets4homes
  - crawler
  - serp-pagination
  - logic-error
  - parallel-workers
  - socks5-proxy
  - sqlite-wal
---

# Pets4Homes SERP Crawl Prematurely Stopped on Date Window and Empty Pages

## Problem

The `eparse crawl` command for pets4homes `sale/pets` under-collected listings because pagination stopped too early: first on a date-window heuristic, then on empty SERP pages. A full 24h sweep should yield hundreds of listings; broken stop logic produced single-digit counts or partial worker ranges.

## Symptoms

- Crawl stopped after page 1 with ~6 listings saved while a 100-page diagnostic scan found ~294 unique listings in 24h.
- Workers logged `stop=empty_page` mid-range and never reached later assigned pages.
- Parallel runs with six workers showed some finishing at page 85 or 421 while higher pages still had data.
- Mid-crawl HTTP 404 on `/_next/data/{buildId}/...` URLs after Next.js deploys.

## What Didn't Work

- **Stop when oldest listing on page is older than `--since`.** SERP is not strictly date-sorted; boosted old listings sit beside fresh ones on the same page. This heuristic terminated after page 1.
- **`break` on first empty SERP page.** Pagination has gaps (1–2 empty pages, then listings again). Treating empty as end-of-index truncated each worker's range.
- **Caching `buildId` for the entire crawl without refresh.** After a frontend deploy, SERP requests returned 404 until `buildId` was re-discovered from HTML.
- **Serial crawl without proxy rotation.** Worked but was too slow for 500-page sweeps compared to parallel workers with distinct proxy IPs.

## Solution

### 1. Walk every page up to `--max-pages`; filter per listing, not per page

Do not stop pagination based on page content. Filter each SERP stub individually by `published_at >= cutoff` and dedupe with a shared `seen_ids` set.

```python
in_window = [
    item
    for item in serp_listings
    if item.published_at
    and item.published_at >= cutoff
    and _claim_listing(item.id, seen_ids, seen_lock)
]
```

Include both `regularListings` and `boostedListings` from SERP JSON so promoted older ads are still evaluated against the cutoff.

### 2. Continue past empty SERP pages

Empty responses are not a reliable end marker. Log and `continue` to the next page in the worker's assigned range:

```python
if not serp_listings:
    logger.info("worker %s: empty SERP at page %s, continuing", worker_id, page)
    if delay > 0:
        time.sleep(delay)
    continue
```

Only `--max-pages` (and the worker's `page_start`–`page_end` slice) bounds depth.

### 3. Refresh `buildId` on SERP 404/410

Wrap SERP fetch: on 404/410, re-scrape `/sale/pets/` for a new `buildId`, retry once, return `[]` if still missing:

```python
except httpx.HTTPStatusError as exc:
    if exc.response.status_code not in (404, 410):
        raise
    current_build_id = source.discover_build_id()
    try:
        return source.fetch_serp_page(current_build_id, page)
    except httpx.HTTPStatusError as retry_exc:
        if retry_exc.response.status_code in (404, 410):
            return []
        raise
```

Each worker keeps its own `current_build_id` updated in-process.

### 4. Parallel workers with proxy SSID rotation

Split page ranges across workers; require `--proxy-template` or `--proxy` when `workers > 1`. Substitute a unique `{ssid}` token per worker for IP rotation:

```bash
eparse crawl --since 24h --db data/pets.db --max-pages 500 \
  --workers 6 --delay 0.12 \
  --proxy-template 'socks5://...-ssid-{ssid}-...'
```

Use SQLite WAL mode and `busy_timeout` so concurrent worker writes do not deadlock.

### 5. Regression tests

- `test_crawl_does_not_stop_when_page_has_old_boosted_listings` — mixed old boosted + fresh listings on page 1 must not stop pagination.
- `test_crawl_continues_past_empty_serp_page` — empty page 2 with data on pages 1 and 3 must reach `max_pages`.

## Why This Works

Pets4homes SERP order reflects promotion and relevance, not publication time. Per-item date filtering over the full page cap captures all in-window listings regardless of position. Empty pages are transient gaps, not index boundaries. `buildId` is a deploy-scoped token; 404 is the signal to refresh it from live HTML.

## Prevention

- Never use "all items on page older than cutoff → stop" as a termination condition.
- Never `break` the page loop on empty SERP; only stop at range end or hard HTTP errors.
- Log `new in window / on page` per page to distinguish sparse tails from early-stop bugs.
- Treat `--max-pages` as the primary depth control (500 pages ≈ full daily volume; index ends ~page 479).
- Run parallel crawls with distinct proxy IPs when scanning hundreds of pages.
- Compare run totals against baselines (~754 listings / ~722 sellers per 24h at 500 pages).

## Related Issues

- [Marketplace collector plan](../../plans/2026-06-23-001-feat-marketplace-listings-collector-plan.md) — original U4 pagination design (R2 stop-by-window since superseded in code).
- [Marketplace collector requirements](../../brainstorms/2026-06-23-marketplace-listings-collector-requirements.md) — R2 acceptance criteria predates empty-page continuation fix.
