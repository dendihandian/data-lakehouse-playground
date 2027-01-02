# rustfs

[RustFS](https://github.com/rustfs/rustfs) is an S3-compatible object store. It
stands in for AWS S3 and holds the files of the lakehouse tables.

| | |
| --- | --- |
| Image | Built from `rustfs/rustfs:1.1.0` |
| Container | `dlp_rustfs` |
| S3 API | `http://localhost:<RUSTFS_PORT>` from your machine, `http://rustfs:9000` from other services |
| Console | `http://localhost:<RUSTFS_CONSOLE_PORT>/rustfs/console/` |
| Data | `services/rustfs/.volume`, which git ignores |

To start over with an empty store, stop the service and delete
`services/rustfs/.volume`.

The access and secret keys are read when RustFS starts. To change them later,
edit `.env` and run `docker compose up -d rustfs`.

## Buckets

The `warehouse` bucket is created when RustFS starts, and will hold the
lakehouse tables. Public access to it is blocked. To create more buckets at
start-up, add their names to `services/rustfs/buckets.json` and rebuild:

```sh
docker compose up -d --build rustfs
```

Existing buckets are left as they are. Removing a name from the file does not
delete the bucket.

The `warehouse` bucket allows read-only CORS requests from the Lakekeeper UI.
[`lakekeeper_setup`](../lakekeeper_setup/README.md) sets this on every start,
so that the UI's query panel can read tables from your browser. That panel also
needs `rustfs` to resolve on your machine: see
[Querying tables in the UI](../lakekeeper/README.md#querying-tables-in-the-ui).

## Temporary credentials (STS)

RustFS answers STS `AssumeRole` requests on its S3 port. Lakekeeper uses them to
give clients temporary keys, which expire after an hour.

## Console

Open `http://localhost:9001/rustfs/console/` and sign in with
`RUSTFS_ACCESS_KEY` and `RUSTFS_SECRET_KEY`.

## Connecting S3 clients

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

## Known issues

- On macOS, RustFS logs a warning that `/data` is an unsupported FUSE file
  system. This comes from Docker Desktop's bind mounts and is fine for local use.
