"""Command line tool for the pipeline. Run `python main.py --help`."""

import os
import time
from datetime import datetime
from typing import Annotated

import typer
from tabulate import tabulate

app = typer.Typer(
    help="Load the PostgreSQL playground into the lakehouse and model it.",
    no_args_is_help=True,
    add_completion=False,
)


def print_table(rows, headers):
    typer.echo(tabulate(rows, headers=headers, tablefmt="simple_outline"))


def run_ingest(tables=None):
    from utils.ingest import ingest

    counts = ingest(tables) if tables else ingest()
    print_table(sorted(counts.items()), ["Table", "New rows"])


def run_transform():
    from utils.transform import transform

    print_table(transform(), ["Table", "Rows"])


@app.command()
def ingest(
    table: Annotated[
        list[str] | None,
        typer.Option(help="Bronze table to load, for example `product`. Repeat for more. Default: all."),
    ] = None,
):
    """Load new rows from PostgREST into the bronze tables with dlt."""
    from utils.ingest import TABLES

    if unknown := sorted(set(table or ()) - set(TABLES)):
        raise typer.BadParameter(
            f"{', '.join(unknown)}. Choose from {', '.join(TABLES)}.", param_hint="--table"
        )
    run_ingest(table)


@app.command()
def transform():
    """Rebuild and check the silver and gold tables."""
    run_transform()


@app.command()
def run():
    """Ingest, then transform."""
    run_ingest()
    run_transform()


@app.command()
def loop(
    minutes: Annotated[
        float,
        typer.Option(
            envvar="PIPELINE_INTERVAL_MINUTES", help="Minutes between the starts of runs."
        ),
    ] = 15,
):
    """Ingest and transform every few minutes, until stopped."""
    while True:
        started = time.monotonic()
        typer.echo(f"{datetime.now():%Y-%m-%d %H:%M:%S} Starting run")
        try:
            run_ingest()
            run_transform()
        except Exception as error:  # Keep going: the next run may succeed.
            typer.echo(f"Run failed: {error}", err=True)
        wait = max(0, minutes * 60 - (time.monotonic() - started))
        typer.echo(f"Next run in {wait / 60:.1f} minutes")
        time.sleep(wait)


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))  # dlt reads .dlt/ from here
    app()
