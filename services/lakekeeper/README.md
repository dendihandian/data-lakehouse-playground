# lakekeeper

Lakekeeper is an [Iceberg REST catalog](https://iceberg.apache.org/rest-catalog-spec/).
It records which namespaces and tables exist and where their metadata files
are. The table files themselves are in [RustFS](../rustfs/README.md). Lakekeeper
keeps its own data in [catalog_db](../catalog_db/README.md).

| | |
| --- | --- |
| Image | `quay.io/lakekeeper/catalog:v0.15.3` |
| Containers | `dlp_lakekeeper`, and `dlp_lakekeeper_migrate`, which runs once at start-up, then exits |
| Iceberg REST catalog | `http://localhost:<LAKEKEEPER_PORT>/catalog` from your machine, `http://lakekeeper:8181/catalog` from other services |
| UI | `http://localhost:<LAKEKEEPER_PORT>/ui` |

On every start, `lakekeeper_migrate` creates or upgrades Lakekeeper's tables
in `catalog_db`, then exits. Lakekeeper starts after it. Once it is healthy,
[`lakekeeper_setup`](../lakekeeper_setup/README.md) creates the warehouse if it
is missing, then exits too.

Authentication is turned off: anyone who can reach the port can read and change
every table. Do not publish the port outside your machine.

## Setting up Lakekeeper

A new Lakekeeper has no warehouse, so it cannot store tables yet. The
[`lakekeeper_setup`](../lakekeeper_setup/README.md) service does the two steps
below for you, on the first `docker compose up`. Lakekeeper keeps the result in
`catalog_db`.

The steps are described here so that you can see which settings the warehouse
uses, or do them by hand, for example for a second warehouse.

### 1. Bootstrap

Open `http://localhost:8181/ui` and accept the terms of use. Or run:

```sh
curl -X POST http://localhost:8181/management/v1/bootstrap \
  -H 'Content-Type: application/json' \
  --data '{"accept-terms-of-use": true}'
```

This also creates the default project, which the warehouse belongs to. To check
that it worked, `curl http://localhost:8181/management/v1/info` should show
`"bootstrapped": true`.

### 2. Create the warehouse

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
| STS / credential vending | On | RustFS answers STS `AssumeRole`, so clients can get temporary keys. The UI's query panel (DuckDB in the browser) needs this |
| Remote signing | On (default) | The other way clients can reach table files |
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
    "sts-enabled": true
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

## Access to table files

Lakekeeper gives clients two ways to reach the table files in RustFS:

- **Vended credentials (STS).** Lakekeeper calls `AssumeRole` on RustFS and
  hands the client temporary keys that expire after an hour. DuckDB, including
  the query panel in the UI, works only this way.
- **Remote signing.** Before each S3 request, the client asks Lakekeeper to sign
  it, then sends it to RustFS itself. The client gets no keys at all.

The client picks one with the `X-Iceberg-Access-Delegation` header.

Lakekeeper tells clients to reach RustFS at `http://rustfs:9000`. That name only
resolves inside Docker, so clients that read or write tables must run in a
container on the compose network, which Docker names `dlp_dlp_network`. From
your machine you can still use the catalog API and the UI. The UI's query
panel is the exception: see [Querying tables in the UI](#querying-tables-in-the-ui).

## Using the catalog with PyIceberg

Remote signing in PyIceberg needs its fsspec file IO, so install
`pyiceberg[pyarrow,s3fs]`. From a container on `dlp_dlp_network`:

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

## Dropping tables

When a client purges a table, Lakekeeper deletes its files from RustFS in a
background job, usually within a few seconds, not during the request.

## UI

Open `http://localhost:8181/ui` to browse warehouses, namespaces and tables,
including each table's schema and snapshots.

## Querying tables in the UI

The UI has a SQL query panel. It runs DuckDB in your browser, so your browser
reads the table files from RustFS itself. That needs three things:

1. **Vended credentials on the warehouse.** DuckDB cannot use remote signing.
   `lakekeeper_setup` creates the warehouse with STS on, as in
   [Setting up Lakekeeper](#setting-up-lakekeeper).
2. **CORS on the `warehouse` bucket.** `lakekeeper_setup` allows the UI's
   origin, `http://localhost:<LAKEKEEPER_PORT>`, on every start.
3. **`rustfs` resolving on your machine.** Lakekeeper gives clients the address
   `http://rustfs:9000`, which only resolves inside Docker. You do this step
   once, by hand. It works because `RUSTFS_PORT` is 9000.

   On Windows, run this in PowerShell **as administrator**:

   ```powershell
   Add-Content C:\Windows\System32\drivers\etc\hosts "`n127.0.0.1 rustfs"
   ```

   On Linux or macOS:

   ```sh
   echo '127.0.0.1 rustfs' | sudo tee -a /etc/hosts
   ```

Then expand **lakehouse** in the tree on the left. That attaches the warehouse
as the `lakehouse` catalog, so queries name tables in three parts:

```sql
SELECT * FROM lakehouse.bronze.product LIMIT 10;
```

| Error in the query panel | Cause |
| --- | --- |
| `Catalog "lakehouse" does not exist` | The warehouse is not expanded in the tree yet |
| Vended credentials (STS) disabled | The warehouse has STS off |
| Storage endpoint `http://rustfs:9000` could not be reached | The hosts line in step 3 is missing |
