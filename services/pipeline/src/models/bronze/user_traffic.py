"""bronze.user_traffic: page views, loaded by dlt from PostgREST.

Page views are only ever added: each load fetches rows after the last loaded id.
"""

RESOURCE = {
    "name": "user_traffic",
    "write_disposition": "append",
    "endpoint": {
        "path": "user_traffic",
        "params": {"order": "id", "id": "gt.{incremental.start_value}"},
        "incremental": {"cursor_path": "id", "initial_value": 0},
    },
}
