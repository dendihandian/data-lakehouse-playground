# lakekeeper_setup

Sets up [Lakekeeper](../lakekeeper/README.md) after it starts, then exits. A new
Lakekeeper has no warehouse, so it cannot store tables until this has run.

| | |
| --- | --- |
| Image | Built from `curlimages/curl:8.24.0` |
| Container | `dlp_lakekeeper_setup` |
| Starts | After `rustfs` and `lakekeeper` are healthy |

It runs `setup.sh`, which does three steps:

1. **Bootstrap.** Accepts Lakekeeper's terms of use, which also creates the
   default project that the warehouse belongs to.
2. **Create the warehouse.** Creates the `lakehouse` warehouse, which stores
   tables under `s3://warehouse/lakehouse/` in RustFS, with the settings in
   [Setting up Lakekeeper](../lakekeeper/README.md#setting-up-lakekeeper). It
   gives Lakekeeper `RUSTFS_ACCESS_KEY` and `RUSTFS_SECRET_KEY` from `.env`.
3. **Allow the UI to read the bucket.** Sets CORS on the `warehouse` bucket so
   that `http://localhost:<LAKEKEEPER_PORT>` can read files. This is for the
   [query panel in the Lakekeeper UI](../lakekeeper/README.md#querying-tables-in-the-ui).
   This step runs on every start.

Steps 1 and 2 are skipped if they are already done, so the service runs on every
`docker compose up` and normally only logs that there is nothing to do. To see
what it did:

```sh
docker logs dlp_lakekeeper_setup
```

`docker compose ps -a` shows it as `Exited (0)` when it succeeded. If it
failed, its log shows Lakekeeper's error. A wrong RustFS endpoint or key fails
here, because Lakekeeper writes a test file to the bucket before it saves the
warehouse.

## Changing the warehouse

The script only creates the warehouse when none named `lakehouse` exists. It
does not update an existing one, so editing `setup.sh` or changing the RustFS
keys in `.env` leaves the warehouse as it is. Change the warehouse in the
Lakekeeper UI instead, or start over with an empty catalog, as described in
[catalog_db](../catalog_db/README.md#where-the-data-is).
