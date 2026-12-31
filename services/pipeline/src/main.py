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


def run_ingest():
    from ingest import ingest

    counts = ingest()
    print_table(sorted(counts.items()), ["Table", "New rows"])


def run_transform(select=None):
    from transform import transform

    rows = transform(select)
    if rows:
        print_table(rows, ["Node", "Type", "Status"])
    else:
        typer.echo("No dbt models or tests matched.")


@app.command()
def ingest():
    """Load new rows from PostgREST into the bronze tables with dlt."""
    run_ingest()


@app.command()
def transform(
    select: Annotated[
        str | None, typer.Option(help="dbt selector, for example `gold` or `product+`.")
    ] = None,
):
    """Build and test the silver and gold tables with dbt."""
    run_transform(select)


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
