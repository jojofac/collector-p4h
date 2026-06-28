import csv
import json
from pathlib import Path

import typer
from rich.console import Console

from eparse.commands.filter import run_filter
from eparse.config import DEFAULT_DB_PATH

console = Console()


def export_cmd(
    output: Path = typer.Option(..., "--output", "-o", help="Output file path."),
    format: str = typer.Option("csv", "--format", "-f", help="Export format: csv or json."),
    db: Path = typer.Option(DEFAULT_DB_PATH, "--db", help="SQLite database path."),
    published_within: str | None = typer.Option(None),
    seller_registered_within: str | None = typer.Option(None),
    seller_inactive_before: str | None = typer.Option(None),
    max_active_listings: int | None = typer.Option(None),
    no_seller_rating: bool = typer.Option(False),
) -> None:
    """Export filtered listings to CSV or JSON."""
    rows = run_filter(
        db=db,
        published_within=published_within,
        seller_registered_within=seller_registered_within,
        seller_inactive_before=seller_inactive_before,
        max_active_listings=max_active_listings,
        no_seller_rating=no_seller_rating,
    )
    records = [dict(row) for row in rows]
    output.parent.mkdir(parents=True, exist_ok=True)

    if format.lower() == "json":
        output.write_text(json.dumps(records, indent=2), encoding="utf-8")
    elif format.lower() == "csv":
        if not records:
            output.write_text("", encoding="utf-8")
        else:
            with output.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=records[0].keys())
                writer.writeheader()
                writer.writerows(records)
    else:
        raise typer.BadParameter("Format must be csv or json.")

    console.print(f"[green]Exported {len(records)} rows to {output}[/green]")
