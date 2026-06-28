from pathlib import Path

import typer

from eparse.commands.crawl import crawl_cmd
from eparse.commands.export import export_cmd
from eparse.commands.filter import filter_cmd

app = typer.Typer(
    name="eparse",
    help="Collect and filter marketplace listings for market analysis.",
    no_args_is_help=True,
)

app.command("crawl")(crawl_cmd)
app.command("filter")(filter_cmd)
app.command("export")(export_cmd)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
