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

| Service  | Image                         | Container    | Address on your machine                         |
| -------- | ----------------------------- | ------------ | ----------------------------------------------- |
| `rustfs` | Built from `rustfs/rustfs:1.1.0` | `dlp_rustfs` | S3 API: `http://localhost:<RUSTFS_PORT>`<br>Console: `http://localhost:<RUSTFS_CONSOLE_PORT>/rustfs/console/` |
| `catalog_db` | `postgres:18.3-alpine3.23` | `dlp_catalog_db` | Not published; only Lakekeeper uses it |
| `lakekeeper` | `quay.io/lakekeeper/catalog:v0.15.3` | `dlp_lakekeeper` | Iceberg REST catalog: `http://localhost:<LAKEKEEPER_PORT>/catalog`<br>UI: `http://localhost:<LAKEKEEPER_PORT>/ui` |
| `lakekeeper_migrate` | `quay.io/lakekeeper/catalog:v0.15.3` | `dlp_lakekeeper_migrate` | Runs once at start-up, then exits |

## Requirements

- Docker with Docker Compose v2 (`docker compose`)

### Usage per service

| Service      | Memory idle | Memory while writing | Image on disk |
| ------------ | ----------- | -------------------- | ------------- |
| `rustfs`     | 115 MB      | 320 MB               | 260 MB        |
| `catalog_db` | 80 MB       | 80 MB                | 110 MB        |
| `lakekeeper` | 30 MB       | 100 MB               | 85 MB         |
| **Total**    | **about 225 MB** | **about 500 MB** | **about 455 MB** |

`lakekeeper_migrate` shares the `lakekeeper` image and exits after start-up. CPU stays under 3% of one core when idle.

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
   `lakekeeper_migrate` shows `Exited (0)`:

   ```sh
   docker compose ps -a
   ```

5. The first time, set up Lakekeeper and create the warehouse, as described in
   [Setting up Lakekeeper](#setting-up-lakekeeper).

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

The access and secret keys are read when RustFS starts. To change them later,
edit `.env` and run `docker compose up -d rustfs`.

## RustFS

RustFS stores objects in `services/rustfs/.volume`, which git ignores. To start
over with an empty store, stop the service and delete that folder.

### Buckets

The `warehouse` bucket is created when RustFS starts, and will hold the
lakehouse tables. Public access to it is blocked. To create more buckets at
start-up, add their names to `services/rustfs/buckets.json` and rebuild:

```sh
docker compose up -d --build rustfs
```

Existing buckets are left as they are. Removing a name from the file does not
delete the bucket.

### Console

Open `http://localhost:9001/rustfs/console/` and sign in with
`RUSTFS_ACCESS_KEY` and `RUSTFS_SECRET_KEY`.

### Connecting S3 clients

Use these settings in any S3 client or SDK:

| Setting        | Value                                                        |
| -------------- | ------------------------------------------------------------ |
| Endpoint       | `http://localhost:9000` from your machine, `http://rustfs:9000` from other services |
| Region         | `us-east-1`                                                  |
| Addressing     | Path style. RustFS does not serve virtual-host-style URLs here |
| Access key     | `RUSTFS_ACCESS_KEY`                                          |
| Secret key     | `RUSTFS_SECRET_KEY`                                          |

For example, with Python and boto3:

```python
import boto3
from botocore.config import Config

s3 = boto3.client(
    "s3",
    endpoint_url="http://localhost:9000",
    region_name="us-east-1",
    aws_access_key_id="admin",
    aws_secret_access_key="<RUSTFS_SECRET_KEY>",
    config=Config(s3={"addressing_style": "path"}),
)
s3.put_object(Bucket="warehouse", Key="hello.txt", Body=b"hello")
```

## Lakekeeper

Lakekeeper is an [Iceberg REST catalog](https://iceberg.apache.org/rest-catalog-spec/).
It records which namespaces and tables exist and where their metadata files
are. The table files themselves are in RustFS. Lakekeeper keeps its own data in
`catalog_db`, stored in `services/catalog_db/.volume`.

On every start, `lakekeeper_migrate` creates or upgrades Lakekeeper's tables
in `catalog_db`, then exits. Lakekeeper starts after it.

Authentication is turned off: anyone who can reach the port can read and change
every table. Do not publish the port outside your machine.

### Setting up Lakekeeper

A new Lakekeeper has no warehouse, so it cannot store tables yet. Do these two
steps once, after the first start. Lakekeeper keeps the result in `catalog_db`,
so you only repeat them if you delete `services/catalog_db/.volume`.

#### 1. Bootstrap

Open `http://localhost:8181/ui` and accept the terms of use. Or run:

```sh
curl -X POST http://localhost:8181/management/v1/bootstrap \
  -H 'Content-Type: application/json' \
  --data '{"accept-terms-of-use": true}'
```

This also creates the default project, which the warehouse belongs to. To check
that it worked, `curl http://localhost:8181/management/v1/info` should show
`"bootstrapped": true`.

#### 2. Create the warehouse

A warehouse tells Lakekeeper where to store tables and how to reach the
storage. Create one named `lakehouse` in the UI, or with the command below.
Use these settings:

| Setting | Value | Why |
| --- | --- | --- |
| Warehouse name | `lakehouse` | Clients connect to it by this name |
| Storage type | S3 | RustFS speaks the S3 API |
| Bucket | `warehouse` | Created by RustFS at start-up |
| Key prefix | `lakehouse` | Tables go under `s3://warehouse/lakehouse/` |
| Endpoint | `http://rustfs:9000` | Not `localhost`: Lakekeeper reaches RustFS by its service name inside Docker |
| Region | `us-east-1` | Required, but RustFS ignores it |
| Path-style access | On | Docker service names do not work with virtual-host-style URLs |
| Flavor | `s3-compat` | Not AWS |
| STS / credential vending | Off | RustFS has no STS. Creating the warehouse fails if this is on |
| Remote signing | On (default) | How clients get access to table files |
| Credential type | Access key | |
| Access key ID / secret | `RUSTFS_ACCESS_KEY` / `RUSTFS_SECRET_KEY` from `.env` | |

From the repository directory, this command reads the keys from `.env`:

```sh
set -a; . ./.env; set +a
curl -X POST http://localhost:8181/management/v1/warehouse \
  -H 'Content-Type: application/json' \
  --data @- <<EOF
{
  "warehouse-name": "lakehouse",
  "storage-profile": {
    "type": "s3",
    "bucket": "warehouse",
    "key-prefix": "lakehouse",
    "endpoint": "http://rustfs:9000",
    "region": "us-east-1",
    "path-style-access": true,
    "flavor": "s3-compat",
    "sts-enabled": false
  },
  "storage-credential": {
    "type": "s3",
    "credential-type": "access-key",
    "access-key-id": "$RUSTFS_ACCESS_KEY",
    "secret-access-key": "$RUSTFS_SECRET_KEY"
  }
}
EOF
```

Lakekeeper checks that it can write to the bucket before it saves the
warehouse, so a wrong endpoint or key fails here, not later. To list the
warehouses: `curl http://localhost:8181/management/v1/warehouse`.

### Access to table files

RustFS has no STS, the AWS service for temporary credentials, so Lakekeeper
cannot hand out credentials. It uses **remote signing** instead: before each
S3 request, the client asks Lakekeeper to sign it, then sends it to RustFS
itself. Clients get no RustFS keys.

Lakekeeper tells clients to reach RustFS at `http://rustfs:9000`. That name only
resolves inside Docker, so clients that read or write tables must run in a
container on the `dlp_network` network. From your machine you can still use the
catalog API and the UI.

### Using the catalog with PyIceberg

Remote signing in PyIceberg needs its fsspec file IO, so install
`pyiceberg[pyarrow,s3fs]`. From a container on `dlp_network`:

```python
import pyarrow as pa
from pyiceberg.catalog import load_catalog

catalog = load_catalog("lake", **{
    "type": "rest",
    "uri": "http://lakekeeper:8181/catalog",
    "warehouse": "lakehouse",
    "py-io-impl": "pyiceberg.io.fsspec.FsspecFileIO",
})

catalog.create_namespace_if_not_exists("bronze")
data = pa.table({"trip_id": [1, 2, 3], "fare": [12.5, 8.0, 23.1]})
table = catalog.create_table_if_not_exists("bronze.trips", schema=data.schema)
table.append(data)
print(table.scan().to_arrow())
```

### Dropping tables

When a client purges a table, Lakekeeper deletes its files from RustFS in a
background job, usually within a few seconds, not during the request.

### UI

Open `http://localhost:8181/ui` to browse warehouses, namespaces and tables,
including each table's schema and snapshots.

## Known issues

- On macOS, RustFS logs a warning that `/data` is an unsupported FUSE file
  system. This comes from Docker Desktop's bind mounts and is fine for local use.
