"""Builds the silver and gold tables from the bronze ones that dlt loads.

PyIceberg reads the bronze tables, DuckDB runs each model's SQL on them in
memory, and PyIceberg writes the results. Every run rebuilds every model.
"""

from dataclasses import dataclass
from pathlib import Path

import duckdb
import pyarrow as pa
from pyiceberg.catalog import load_catalog

MODELS_DIR = Path(__file__).parent.parent / "models"
SOURCES = ("bronze.user_traffic", "bronze.product")


@dataclass
class Model:
    """A table built from the SQL in models/<layer>/<name>.sql, checked before it is written."""

    layer: str
    name: str
    unique: tuple[str, ...] = ()
    not_null: tuple[str, ...] = ()

    @property
    def identifier(self):
        return f"{self.layer}.{self.name}"


# Built in this order. A model's SQL can read the bronze tables and the models above it.
MODELS = (
    Model("silver", "user_traffic", unique=("id",), not_null=("id", "accessed_at")),
    Model("silver", "product", unique=("id",), not_null=("id", "price")),
    Model("gold", "daily_traffic_by_country"),
    Model("gold", "product_category_summary", unique=("category",), not_null=("category",)),
)


def catalog():
    """Connects to Lakekeeper, with the same settings as dlt in .dlt/config.toml.

    RustFS cannot hand out temporary credentials, so Lakekeeper signs each S3
    request instead. PyIceberg supports that only in its fsspec file IO.
    """
    return load_catalog("lakehouse", **{
        "type": "rest",
        "uri": "http://lakekeeper:8181/catalog",
        "warehouse": "lakehouse",
        "py-io-impl": "pyiceberg.io.fsspec.FsspecFileIO",
    })


def expose(db: duckdb.DuckDBPyConnection, identifier: str, data: pa.Table):
    """Makes `data` readable in SQL as `identifier`, for example bronze.product."""
    name = identifier.replace(".", "__")
    db.register(name, data)
    db.execute(f"create view {identifier} as select * from {name}")


def count(db: duckdb.DuckDBPyConnection, sql: str) -> int:
    [(number,)] = db.sql(sql).fetchall()
    return number


def problems(db: duckdb.DuckDBPyConnection, model: Model) -> list[str]:
    """Runs the model's checks on its result, exposed as model.identifier."""
    found = []
    for column in model.unique:
        repeated = count(
            db,
            f"select count(*) from (select {column} from {model.identifier} "
            f"where {column} is not null group by {column} having count(*) > 1)",
        )
        if repeated:
            found.append(f"{column} has {repeated} repeated values")
    for column in model.not_null:
        empty = count(db, f"select count(*) from {model.identifier} where {column} is null")
        if empty:
            found.append(f"{column} is null in {empty} rows")
    return found


def write(lake, identifier: str, data: pa.Table):
    """Replaces the table's rows with `data`, creating the table or adding new columns first."""
    lake.create_namespace_if_not_exists(identifier.split(".")[0])
    table = lake.create_table_if_not_exists(identifier, schema=data.schema)
    with table.update_schema() as update:
        update.union_by_name(data.schema)
    table.overwrite(data)


def transform() -> list[tuple[str, int]]:
    """Builds every model and returns one (table, rows) pair per model.

    Stops at the first model whose checks fail, without writing it. The models
    before it are already written.
    """
    lake = catalog()
    db = duckdb.connect()
    db.execute("set TimeZone = 'UTC'")  # so that dates cut timestamps at UTC midnight
    for layer in ("bronze", "silver", "gold"):
        db.execute(f"create schema {layer}")
    for identifier in SOURCES:
        expose(db, identifier, lake.load_table(identifier).scan().to_arrow())

    built = []
    for model in MODELS:
        sql = (MODELS_DIR / model.layer / f"{model.name}.sql").read_text()
        data = db.sql(sql).to_arrow_table()
        expose(db, model.identifier, data)
        if found := problems(db, model):
            raise RuntimeError(f"{model.identifier} was not written: {'; '.join(found)}")
        write(lake, model.identifier, data)
        built.append((model.identifier, data.num_rows))
    return built
