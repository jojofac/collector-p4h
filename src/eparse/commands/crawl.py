import logging
import secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import httpx
import typer
from rich.console import Console

from eparse.config import DEFAULT_DB_PATH, DEFAULT_MAX_PAGES, DEFAULT_REQUEST_DELAY, Settings
from eparse.db.repository import Repository
from eparse.duration import cutoff_from_duration
from eparse.http import HttpClient
from eparse.proxy import proxy_with_ssid
from eparse.sources.pets4homes import Pets4HomesSource

logger = logging.getLogger(__name__)
console = Console()


@dataclass
class CrawlStats:
    collected: int = 0
    sellers: set[str] = field(default_factory=set)
    failed_slugs: list[str] = field(default_factory=list)


def _page_ranges(max_pages: int, workers: int) -> list[tuple[int, int]]:
    chunk = (max_pages + workers - 1) // workers
    ranges: list[tuple[int, int]] = []
    start = 1
    while start <= max_pages:
        end = min(start + chunk - 1, max_pages)
        ranges.append((start, end))
        start = end + 1
    return ranges


def _claim_listing(listing_id: str, seen_ids: set[str], lock: threading.Lock) -> bool:
    with lock:
        if listing_id in seen_ids:
            return False
        seen_ids.add(listing_id)
        return True


def _crawl_page_range(
    *,
    worker_id: int,
    page_start: int,
    page_end: int,
    build_id: str,
    cutoff: datetime,
    db_path: Path,
    proxy_url: str | None,
    delay: float,
    seen_ids: set[str],
    seen_lock: threading.Lock,
    stats: CrawlStats,
    stats_lock: threading.Lock,
) -> tuple[int, str]:
    repo = Repository(db_path)
    repo.init_db()
    collected = 0
    stop_reason = "completed"
    current_build_id = build_id

    settings = Settings(db_path=db_path, proxy_url=proxy_url, request_delay=delay)
    try:
        with HttpClient(settings) as http:
            source = Pets4HomesSource(http)

            def fetch_serp(page: int) -> list:
                nonlocal current_build_id
                try:
                    return source.fetch_serp_page(current_build_id, page)
                except httpx.HTTPStatusError as exc:
                    if exc.response.status_code not in (404, 410):
                        raise
                    # buildId may have rotated — refresh once and retry
                    current_build_id = source.discover_build_id()
                    logger.info(
                        "worker %s: refreshed buildId at page %s -> %s",
                        worker_id,
                        page,
                        current_build_id,
                    )
                    try:
                        return source.fetch_serp_page(current_build_id, page)
                    except httpx.HTTPStatusError as retry_exc:
                        if retry_exc.response.status_code in (404, 410):
                            return []
                        raise

            for page in range(page_start, page_end + 1):
                serp_listings = fetch_serp(page)
                if not serp_listings:
                    logger.info(
                        "worker %s: empty SERP at page %s, continuing",
                        worker_id,
                        page,
                    )
                    if delay > 0:
                        time.sleep(delay)
                    continue

                in_window = [
                    item
                    for item in serp_listings
                    if item.published_at
                    and item.published_at >= cutoff
                    and _claim_listing(item.id, seen_ids, seen_lock)
                ]
                logger.info(
                    "worker %s page %s: %s new in window / %s on page",
                    worker_id,
                    page,
                    len(in_window),
                    len(serp_listings),
                )

                for stub in in_window:
                    try:
                        listing, seller = source.fetch_listing_detail(
                            current_build_id, stub.slug, is_boosted=stub.is_boosted
                        )
                        repo.upsert_seller(seller)
                        repo.upsert_listing(listing)
                        collected += 1
                        with stats_lock:
                            stats.collected += 1
                            stats.sellers.add(seller.id)
                    except Exception as exc:
                        logger.warning(
                            "worker %s failed listing %s: %s", worker_id, stub.slug, exc
                        )
                        with stats_lock:
                            stats.failed_slugs.append(stub.slug)
                    if delay > 0:
                        time.sleep(delay)

                if delay > 0:
                    time.sleep(delay)
    finally:
        repo.close()

    return collected, stop_reason


def run_crawl(
    *,
    since: str = "24h",
    db: Path = DEFAULT_DB_PATH,
    proxy: str | None = None,
    proxy_template: str | None = None,
    delay: float = DEFAULT_REQUEST_DELAY,
    max_pages: int = DEFAULT_MAX_PAGES,
    workers: int = 1,
) -> None:
    if workers < 1:
        raise ValueError("workers must be >= 1")
    if workers > 1 and not proxy_template and not proxy:
        raise ValueError("Parallel crawl requires --proxy-template or --proxy")

    repo = Repository(db)
    repo.init_db()
    existing = {
        row[0]
        for row in repo.connect().execute("SELECT id FROM listings").fetchall()
    }
    repo.close()
    if existing:
        console.print(f"[green]Resuming:[/green] {len(existing)} listings already in DB")

    cutoff = cutoff_from_duration(since)

    # Discover buildId once (direct unless static proxy given)
    discover_proxy = proxy
    if workers > 1 and proxy_template:
        discover_proxy = proxy_with_ssid(proxy_template, secrets.token_hex(6))

    discover_settings = Settings(db_path=db, proxy_url=discover_proxy, request_delay=0)
    with HttpClient(discover_settings) as http:
        build_id = Pets4HomesSource(http).discover_build_id()

    console.print(f"[green]Discovered buildId:[/green] {build_id}")
    console.print(f"[green]Cutoff:[/green] {cutoff.isoformat()} (since {since})")
    console.print(f"[green]Max SERP pages:[/green] {max_pages}")
    console.print(f"[green]Workers:[/green] {workers}")

    seen_ids: set[str] = set(existing)
    seen_lock = threading.Lock()
    stats = CrawlStats()
    stats_lock = threading.Lock()

    ranges = _page_ranges(max_pages, workers)
    console.print(f"[green]Page ranges:[/green] {ranges}")

    if workers == 1:
        proxy_url = proxy or (proxy_with_ssid(proxy_template) if proxy_template else None)
        collected, stop_reason = _crawl_page_range(
            worker_id=0,
            page_start=ranges[0][0],
            page_end=ranges[0][1],
            build_id=build_id,
            cutoff=cutoff,
            db_path=db,
            proxy_url=proxy_url,
            delay=delay,
            seen_ids=seen_ids,
            seen_lock=seen_lock,
            stats=stats,
            stats_lock=stats_lock,
        )
        console.print(
            f"[bold]Done.[/bold] Listings saved: {collected}, "
            f"sellers: {len(stats.sellers)}, stop: {stop_reason}"
        )
    else:
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = []
            for worker_id, (page_start, page_end) in enumerate(ranges):
                if proxy_template:
                    worker_proxy = proxy_with_ssid(proxy_template, secrets.token_hex(6))
                else:
                    worker_proxy = proxy
                console.print(
                    f"[cyan]Worker {worker_id}[/cyan]: pages {page_start}-{page_end}, "
                    f"proxy ssid={worker_proxy.split('ssid-')[1].split('-')[0] if 'ssid-' in (worker_proxy or '') else 'direct'}"
                )
                futures.append(
                    executor.submit(
                        _crawl_page_range,
                        worker_id=worker_id,
                        page_start=page_start,
                        page_end=page_end,
                        build_id=build_id,
                        cutoff=cutoff,
                        db_path=db,
                        proxy_url=worker_proxy,
                        delay=delay,
                        seen_ids=seen_ids,
                        seen_lock=seen_lock,
                        stats=stats,
                        stats_lock=stats_lock,
                    )
                )

            for future in as_completed(futures):
                collected, stop_reason = future.result()
                console.print(
                    f"[dim]Worker finished:[/dim] +{collected} listings, stop={stop_reason}"
                )

        console.print(
            f"[bold]Done.[/bold] Listings saved: {stats.collected}, "
            f"sellers: {len(stats.sellers)}, workers: {workers}"
        )

    if stats.failed_slugs:
        console.print(
            f"[yellow]Failed slugs ({len(stats.failed_slugs)}):[/yellow] "
            f"{stats.failed_slugs[:10]}"
        )


def crawl_cmd(
    since: str = typer.Option("24h", help="Collect listings published within this window."),
    db: Path = typer.Option(DEFAULT_DB_PATH, "--db", help="SQLite database path."),
    proxy: str | None = typer.Option(None, help="Static SOCKS5 proxy URL."),
    proxy_template: str | None = typer.Option(
        None,
        "--proxy-template",
        help="SOCKS5 URL with {ssid} token — each worker gets a unique IP.",
    ),
    delay: float = typer.Option(DEFAULT_REQUEST_DELAY, help="Delay between HTTP requests (seconds)."),
    max_pages: int = typer.Option(DEFAULT_MAX_PAGES, help="Safety cap on SERP pages."),
    workers: int = typer.Option(1, help="Parallel workers (each uses its own proxy IP when template set)."),
) -> None:
    """Crawl pets4homes sale/pets listings into the local database."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    run_crawl(
        since=since,
        db=db,
        proxy=proxy,
        proxy_template=proxy_template,
        delay=delay,
        max_pages=max_pages,
        workers=workers,
    )
