"""Loads tables from the PostgreSQL playground's REST API into bronze Iceberg tables."""

import os

import dlt
from dlt.destinations import filesystem
from dlt.sources.rest_api import rest_api_source

PIPELINE_NAME = "postgrest_to_bronze"
DATASET = "bronze"
TABLES = ("user_traffic", "product")
PAGE_SIZE = 5000


def postgrest_source():
    """Defines what to fetch from PostgREST, and how each table is loaded."""
    return rest_api_source({
        "client": {"base_url": os.environ["POSTGREST_URL"]},
        "resource_defaults": {
            "endpoint": {
                "paginator": {
                    "type": "offset",
                    "limit": PAGE_SIZE,
                    "total_path": None,
                    "stop_after_empty_page": True,
                },
            },
        },
        "resources": [
            {
                # Page views are only ever added: fetch rows after the last loaded id.
                "name": "user_traffic",
                "write_disposition": "append",
                "endpoint": {
                    "path": "user_traffic",
                    "params": {"order": "id", "id": "gt.{incremental.start_value}"},
                    "incremental": {"cursor_path": "id", "initial_value": 0},
                },
            },
            {
                # Products change: fetch rows updated since the last load and
                # update them in place, by id.
                "name": "product",
                "primary_key": "id",
                "write_disposition": {"disposition": "merge", "strategy": "upsert"},
                "endpoint": {
                    "path": "product",
                    "params": {
                        "order": "updated_at,id",
                        "updated_at": "gt.{incremental.start_value}",
                    },
                    "incremental": {
                        "cursor_path": "updated_at",
                        "initial_value": "1970-01-01T00:00:00+00:00",
                    },
                },
            },
        ],
    })


def lakehouse_destination():
    """Iceberg tables in RustFS, registered in Lakekeeper (see .dlt/config.toml)."""
    return filesystem(
        bucket_url="s3://warehouse/lakehouse",
        credentials={
            "aws_access_key_id": os.environ["RUSTFS_ACCESS_KEY"],
            "aws_secret_access_key": os.environ["RUSTFS_SECRET_KEY"],
            "endpoint_url": "http://rustfs:9000",
            "region_name": "us-east-1",
        },
    )


def ingest():
    """Runs the load and returns the number of new rows per table."""
    pipeline = dlt.pipeline(
        pipeline_name=PIPELINE_NAME,
        destination=lakehouse_destination(),
        dataset_name=DATASET,
    )
    pipeline.run(postgrest_source(), table_format="iceberg")
    row_counts = pipeline.last_trace.last_normalize_info.row_counts
    return {table: row_counts.get(table, 0) for table in TABLES}
