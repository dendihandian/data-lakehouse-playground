"""Builds and tests the silver and gold tables with dbt."""

from pathlib import Path

from dbt.cli.main import dbtRunner

DBT_DIR = Path(__file__).parent / "dbt"


def transform(select=None):
    """Runs `dbt build`, which builds the models and runs their tests in order.

    Returns one (name, kind, status) row per node, and raises if anything failed.
    """
    args = ["build", "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR)]
    if select:
        args += ["--select", select]
    result = dbtRunner().invoke(args)
    if result.exception:
        raise RuntimeError(f"dbt could not run: {result.exception}")
    rows = [
        (r.node.name, r.node.resource_type, str(r.status)) for r in result.result.results
    ]
    if not result.success:
        failed = [name for name, _, status in rows if status in ("error", "fail")]
        raise RuntimeError(f"dbt build failed: {', '.join(failed) or 'see the log above'}")
    return rows
