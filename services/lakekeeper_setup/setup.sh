#!/bin/sh
# Sets up Lakekeeper after its first start: accepts the terms of use, then
# creates the lakehouse warehouse in RustFS. Each step is skipped if it is
# already done, so this runs on every start.
set -eu

api=http://lakekeeper:8181/management/v1

if curl -fsS "$api/info" | grep -q '"bootstrapped":true'; then
  echo "Lakekeeper is already bootstrapped"
else
  curl -sS --fail-with-body -X POST "$api/bootstrap" \
    -H 'Content-Type: application/json' \
    --data '{"accept-terms-of-use": true}'
  echo "Bootstrapped Lakekeeper"
fi

if curl -fsS "$api/warehouse" | grep -q '"name":"lakehouse"'; then
  echo "The lakehouse warehouse already exists"
else
  # Lakekeeper writes a test file to the bucket before it saves the warehouse,
  # so a wrong endpoint or key fails here.
  curl -sS --fail-with-body -X POST "$api/warehouse" \
    -H 'Content-Type: application/json' \
    --data @- <<JSON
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
JSON
  echo
  echo "Created the lakehouse warehouse"
fi

# The query panel in the Lakekeeper UI runs DuckDB in the browser, which reads
# table files from RustFS directly, so the bucket must allow the UI's origin.
curl -sS --fail-with-body -o /dev/null -X PUT "http://rustfs:9000/warehouse?cors" \
  --aws-sigv4 "aws:amz:us-east-1:s3" \
  --user "$RUSTFS_ACCESS_KEY:$RUSTFS_SECRET_KEY" \
  -H 'Content-Type: application/xml' \
  --data-binary @- <<XML
<CORSConfiguration>
  <CORSRule>
    <AllowedOrigin>http://localhost:$LAKEKEEPER_PORT</AllowedOrigin>
    <AllowedMethod>GET</AllowedMethod>
    <AllowedMethod>HEAD</AllowedMethod>
    <AllowedHeader>*</AllowedHeader>
    <ExposeHeader>ETag</ExposeHeader>
    <ExposeHeader>Content-Length</ExposeHeader>
    <ExposeHeader>Content-Range</ExposeHeader>
    <MaxAgeSeconds>3600</MaxAgeSeconds>
  </CORSRule>
</CORSConfiguration>
XML
echo "Allowed the Lakekeeper UI to read the warehouse bucket"
