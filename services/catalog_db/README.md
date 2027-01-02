# catalog_db

The Postgres database where [Lakekeeper](../lakekeeper/README.md) keeps its
catalog: which namespaces and tables exist, and where their metadata files are.
The table files themselves are in [RustFS](../rustfs/README.md).

| | |
| --- | --- |
| Image | `postgres:18.3-alpine3.23` |
| Container | `dlp_catalog_db` |
| Address | Not published; only Lakekeeper uses it |
| Database and user | `lakekeeper`, with the password `CATALOG_DB_PASSWORD` from `.env` |
| Data | Docker volume `dlp_catalog_db_data` |

On every start, `lakekeeper_migrate` creates or upgrades Lakekeeper's tables in
this database, then exits.

## Where the data is

The data is in a Docker volume, not in a folder of this repository. Postgres
must own its data folder and limit it to mode `0700`. A folder on a Windows
drive, mounted into the container, cannot keep Linux owners and modes, so
Postgres fails to start there. A Docker volume works the same on every system.

`docker compose down` keeps the volume. To start over with an empty catalog:

```sh
docker compose down
docker volume rm dlp_catalog_db_data
docker compose up -d
```

[`lakekeeper_setup`](../lakekeeper_setup/README.md) then creates the warehouse
again. The table files stay in RustFS, but the new catalog no longer knows
about them.
`docker compose down -v` also deletes the volume.
