"""Loads tables from the PostgreSQL playground's REST API into bronze Iceberg tables.

Each bronze table is defined in models/bronze/<table>.py.
"""

import os

import dlt
from dlt.destinations import filesystem
from dlt.sources.rest_api import rest_api_source

from models.bronze import product, user_traffic

PIPELINE_NAME = "postgrest_to_bronze"
DATASET = "bronze"
RESOURCES = (user_traffic.RESOURCE, product.RESOURCE)
TABLES = tuple(resource["name"] for resource in RESOURCES)
PAGE_SIZE = 5000


def postgrest_source():
    """Defines what to fetch from PostgREST, with paging shared by all tables."""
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
        "resources": list(RESOURCES),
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


def ingest(tables=TABLES):
    """Loads the given bronze tables, all by default, and returns the number of new rows per table."""
    pipeline = dlt.pipeline(
        pipeline_name=PIPELINE_NAME,
        destination=lakehouse_destination(),
        dataset_name=DATASET,
    )
    pipeline.run(postgrest_source().with_resources(*tables), table_format="iceberg")
    row_counts = pipeline.last_trace.last_normalize_info.row_counts
    return {table: row_counts.get(table, 0) for table in tables}
