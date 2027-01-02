# Data Lakehouse Playground

A local data lakehouse to experiment with. [RustFS](https://github.com/rustfs/rustfs),
an S3-compatible object store, stands in for AWS S3, and
[Lakekeeper](https://github.com/lakekeeper/lakekeeper) is the Apache Iceberg
catalog that keeps track of the tables stored there. Everything runs with
Docker Compose.

```text
PyIceberg, Trino, ... ──REST──▶ lakekeeper ──▶ catalog_db (Postgres)
        │                          │ signs S3 requests
        └──── Parquet files ───────┴──▶ rustfs   s3://warehouse/lakehouse/...
```

## Services

Each service has its own README, linked below, with its details.

| Service  | Image                         | Container    | Address on your machine                         |
| -------- | ----------------------------- | ------------ | ----------------------------------------------- |
| [`rustfs`](services/rustfs/README.md) | Built from `rustfs/rustfs:1.1.0` | `dlp_rustfs` | S3 API: `http://localhost:<RUSTFS_PORT>`<br>Console: `http://localhost:<RUSTFS_CONSOLE_PORT>/rustfs/console/` |
| [`catalog_db`](services/catalog_db/README.md) | `postgres:18.3-alpine3.23` | `dlp_catalog_db` | Not published; only Lakekeeper uses it |
| [`lakekeeper`](services/lakekeeper/README.md) | `quay.io/lakekeeper/catalog:v0.15.3` | `dlp_lakekeeper` | Iceberg REST catalog: `http://localhost:<LAKEKEEPER_PORT>/catalog`<br>UI: `http://localhost:<LAKEKEEPER_PORT>/ui` |
| [`lakekeeper_migrate`](services/lakekeeper/README.md) | `quay.io/lakekeeper/catalog:v0.15.3` | `dlp_lakekeeper_migrate` | Runs once at start-up, then exits |
| [`lakekeeper_setup`](services/lakekeeper_setup/README.md) | Built from `curlimages/curl:8.24.0` | `dlp_lakekeeper_setup` | Creates the `lakehouse` warehouse if it is missing, then exits |

[`pipeline`](services/pipeline/README.md) loads the PostgreSQL playground's
tables into the lakehouse and builds tables from them. It is not in
`docker-compose.yml` for now; its README shows how to run it.

## Requirements

- Docker with Docker Compose v2 (`docker compose`)

### Usage per service

| Service      | Memory idle | Memory while writing | Image on disk |
| ------------ | ----------- | -------------------- | ------------- |
| `rustfs`     | 115 MB      | 320 MB               | 260 MB        |
| `catalog_db` | 80 MB       | 80 MB                | 110 MB        |
| `lakekeeper` | 30 MB       | 100 MB               | 85 MB         |
| **Total**    | **about 225 MB** | **about 500 MB** | **about 455 MB** |

`lakekeeper_migrate` shares the `lakekeeper` image, and it and `lakekeeper_setup` exit after start-up. CPU stays under 3% of one core when idle.

These are approximate figures, measured on an Apple silicon Mac with 2 cores
and 1 GB of memory for Docker, while writing a 35 MB table with PyIceberg.
Give Docker at least 2 GB if you also run other projects or larger writes.

## Setup

1. From the repository directory, create your `.env` file:

   ```sh
   cp .env.example .env
   ```

2. Edit `.env` and set the three secrets. For example:

   | Variable | Value |
   | --- | --- |
   | `RUSTFS_SECRET_KEY` | output of `openssl rand -hex 16` |
   | `CATALOG_DB_PASSWORD` | output of `openssl rand -hex 16` |
   | `LAKEKEEPER_ENCRYPTION_KEY` | output of `openssl rand -hex 32` |

3. Build and start the services:

   ```sh
   docker compose up -d --build
   ```

4. Check that `rustfs`, `catalog_db` and `lakekeeper` are running, and that
   `lakekeeper_migrate` and `lakekeeper_setup` show `Exited (0)`:

   ```sh
   docker compose ps -a
   ```

   `lakekeeper_setup` creates the `lakehouse` warehouse on the first start, so
   Lakekeeper is then ready to store tables. If it shows another exit code,
   `docker logs dlp_lakekeeper_setup` shows why.

## Configuration

| Variable              | Description                                             | Example |
| --------------------- | ------------------------------------------------------- | ------- |
| `RUSTFS_ACCESS_KEY`   | Access key of the RustFS root user. Required            | `admin` |
| `RUSTFS_SECRET_KEY`   | Secret key of the RustFS root user. Required            |         |
| `RUSTFS_PORT`         | Port for the S3 API on your machine                     | `9000`  |
| `RUSTFS_CONSOLE_PORT` | Port for the RustFS web console on your machine         | `9001`  |
| `CATALOG_DB_PASSWORD` | Password of Lakekeeper's Postgres database. Required. Use letters and digits only, because it is part of a database URL | |
| `LAKEKEEPER_PORT`     | Port for the Lakekeeper catalog and UI on your machine  | `8181`  |
| `LAKEKEEPER_ENCRYPTION_KEY` | Key Lakekeeper uses to encrypt the RustFS keys it stores. Required. Do not change it after the first start, or Lakekeeper can no longer read them | |
| `PIPELINE_POSTGREST_URL` | The PostgreSQL playground's REST API, as seen from inside the pipeline's container | `http://host.docker.internal:3000` |
| `PIPELINE_INTERVAL_MINUTES` | Minutes between the starts of pipeline runs | `15` |

The access and secret keys are read when RustFS starts. To change them later,
edit `.env` and run `docker compose up -d rustfs`.
