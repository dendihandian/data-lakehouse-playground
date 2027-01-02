"""bronze.product: products, loaded by dlt from PostgREST.

Products change: each load fetches rows updated since the last load and
updates them in place, by id.
"""

RESOURCE = {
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
}
