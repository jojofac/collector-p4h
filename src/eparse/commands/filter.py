from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from eparse.config import DEFAULT_DB_PATH
from eparse.db.repository import Repository
from eparse.filter_query import FilterCriteria, build_filter_query

console = Console()


def run_filter(
    *,
    db: Path = DEFAULT_DB_PATH,
    published_within: str | None = None,
    seller_registered_within: str | None = None,
    seller_inactive_before: str | None = None,
    max_active_listings: int | None = None,
    no_seller_rating: bool = False,
) -> list:
    criteria = FilterCriteria(
        published_within=published_within,
        seller_registered_within=seller_registered_within,
        seller_inactive_before=seller_inactive_before,
        max_active_listings=max_active_listings,
        no_seller_rating=no_seller_rating,
    )
    sql, params = build_filter_query(criteria)
    repo = Repository(db)
    rows = repo.query_filtered(sql, tuple(params))
    repo.close()
    return rows


def _print_rows(rows: list) -> None:
    if not rows:
        console.print("[yellow]No matching listings.[/yellow]")
        return
    table = Table(show_header=True, header_style="bold")
    columns = rows[0].keys()
    for col in columns:
        table.add_column(col)
    for row in rows:
        table.add_row(*[str(row[col]) if row[col] is not None else "" for col in columns])
    console.print(table)
    console.print(f"[bold]{len(rows)}[/bold] listings matched.")


def filter_cmd(
    db: Path = typer.Option(DEFAULT_DB_PATH, "--db", help="SQLite database path."),
    published_within: str | None = typer.Option(None, help="Listing published within duration, e.g. 24h."),
    seller_registered_within: str | None = typer.Option(None, help="Seller registered within duration."),
    seller_inactive_before: str | None = typer.Option(
        None,
        help="Seller last active at least this long before listing publish, e.g. 30d.",
    ),
    max_active_listings: int | None = typer.Option(None, help="Max seller active listings count."),
    no_seller_rating: bool = typer.Option(False, help="Only sellers without reviews."),
) -> None:
    """Filter stored listings by seller and listing criteria."""
    rows = run_filter(
        db=db,
        published_within=published_within,
        seller_registered_within=seller_registered_within,
        seller_inactive_before=seller_inactive_before,
        max_active_listings=max_active_listings,
        no_seller_rating=no_seller_rating,
    )
    _print_rows(rows)


def filter_cmd_rows(**kwargs):
    return run_filter(**kwargs)
