# pipeline

Loads tables from the PostgreSQL playground into the lakehouse, then builds
cleaned and summarized tables from them. The tables are in three layers, each a
namespace in the Lakekeeper warehouse `lakehouse`:

```text
PostgREST ──dlt──▶ bronze ──PyIceberg + DuckDB──▶ silver ──▶ gold
```

| Layer | Holds | Defined in | Built by |
| --- | --- | --- | --- |
| `bronze` | The source rows, as loaded | `src/models/bronze/<table>.py` | [dlt](https://dlthub.com), in `src/utils/ingest.py` |
| `silver` | One clean row per source row | `src/models/silver/<table>.sql` | `src/utils/transform.py` |
| `gold` | Summaries for analysis | `src/models/gold/<table>.sql` | `src/utils/transform.py` |

The service is not in `docker-compose.yml` for now. Run it with `docker run`,
as described in [Running the pipeline](#running-the-pipeline).

## Requirements

- The services in `docker-compose.yml` running, with `lakekeeper_setup`
  showing `Exited (0)`, which means the `lakehouse` warehouse exists. See
  [lakekeeper_setup](../lakekeeper_setup/README.md).
- The PostgreSQL playground's REST API (PostgREST) reachable at
  `PIPELINE_POSTGREST_URL`. The default, `http://host.docker.internal:3000`,
  is port 3000 on your machine.

## Tables

| Table | Rows | How each run updates it |
| --- | --- | --- |
| `bronze.user_traffic` | Page views | Appends page views with an id above the last one loaded |
| `bronze.product` | Products | Fetches products updated since the last load and updates them in place, by id |
| `silver.user_traffic` | One row per page view, without names and email addresses | Rebuilt |
| `silver.product` | One row per product, with money and ratings as decimals | Rebuilt |
| `gold.daily_traffic_by_country` | Page views, sessions and users per day and country | Rebuilt |
| `gold.product_category_summary` | Products, prices, margins and stock per category | Rebuilt |

dlt adds `_dlt_load_id` and `_dlt_id` columns to the bronze tables. It
remembers where each table's last load stopped in the pipeline's state, which
it stores with the tables.

## Running the pipeline

From the repository directory, build the image:

```sh
docker build -t dlp-pipeline -f services/pipeline/Dockerfile services/pipeline/src
```

Then run a command. This one loads new rows, then rebuilds silver and gold:

```sh
set -a; . ./.env; set +a
docker run --rm --network dlp_dlp_network \
  --add-host host.docker.internal:host-gateway \
  -e POSTGREST_URL="$PIPELINE_POSTGREST_URL" \
  -e RUSTFS_ACCESS_KEY -e RUSTFS_SECRET_KEY \
  dlp-pipeline python main.py run
```

The container must be on `dlp_dlp_network`, the compose network, to reach
Lakekeeper and RustFS by their service names.

| Command | What it does |
| --- | --- |
| `python main.py ingest` | Loads new rows into the bronze tables, and prints how many per table |
| `python main.py transform` | Rebuilds the silver and gold tables, and prints their row counts |
| `python main.py run` | `ingest`, then `transform` |
| `python main.py loop` | `run` every `PIPELINE_INTERVAL_MINUTES` minutes, until stopped. A failed run is logged, and the next one starts on time. This is the image's default command |

## Configuration

| Variable | Description | Example |
| --- | --- | --- |
| `POSTGREST_URL` | PostgREST's address, as seen from inside the container. Set it from `PIPELINE_POSTGREST_URL` in `.env` | `http://host.docker.internal:3000` |
| `PIPELINE_INTERVAL_MINUTES` | Minutes between the starts of runs, for `loop` | `15` |
| `RUSTFS_ACCESS_KEY`, `RUSTFS_SECRET_KEY` | RustFS keys. dlt writes the bronze files with them | |

The transform needs no RustFS keys: Lakekeeper signs its requests, as described
in [Access to table files](../lakekeeper/README.md#access-to-table-files).

## How the transform works

Each run reads every bronze table into memory with PyIceberg. DuckDB then runs
the SQL of each model in the order listed in `MODELS` in `src/utils/transform.py`.
A model's SQL can read the bronze tables and the models listed before it, by
name, for example `from bronze.product` or `from silver.user_traffic`.

Before a model's result is written, its checks run on it: columns that must be
unique, and columns that must not be null. If a check fails, the run stops with
an error that names the model. That model and the ones after it keep their
previous contents.

PyIceberg then replaces the table's rows with the result, creating the table,
or adding new columns, first. Columns removed from a model's SQL stay in the
table, empty.

## Adding a table

To load another table from PostgREST into bronze:

1. Create `src/models/bronze/<table>.py` with a `RESOURCE`: the
   [dlt REST API resource](https://dlthub.com/docs/dlt-ecosystem/verified-sources/rest_api/basic)
   that fetches it. Copy `user_traffic.py` for tables that only grow, or
   `product.py` for tables whose rows change.
2. Add it to `RESOURCES` in `src/utils/ingest.py`.

To add a silver or gold table:

1. Create `src/models/<layer>/<table>.sql` with a `select` query.
2. Add a `Model` to `MODELS` in `src/utils/transform.py`, after the models it reads,
   with its checks.
