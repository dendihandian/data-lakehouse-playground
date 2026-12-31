---
name: compose-services
description: How docker-compose.yml and the services/ folder are structured in this repository, including naming, per-service folders, Dockerfiles, environment variables, ports, volumes and networking. Use when adding, removing, renaming or changing a service, editing docker-compose.yml, writing a service Dockerfile, or adding settings to .env.example.
---

# Docker Compose and the services folder

Every container in this repository is a service in the single root
`docker-compose.yml`, and every service has its own folder under `services/`.
Follow the patterns below so a new service looks like the existing ones.

## Layout

```text
docker-compose.yml          # the only compose file
.env.example                # every setting, with safe defaults
services/
  <service_name>/
    Dockerfile              # always present, even for a plain upstream image
    src/                    # only for services with code built by us
    setup.sh, *.conf, ...   # config files mounted or copied into the container
    .volume/                # runtime data, ignored by git (**/.volume)
```

- Name the folder after the compose service, in `snake_case`: `data_generator`,
  `playground_ui`.
- Put application code in `src/`, with its manifest (`pyproject.toml`,
  `package.json`) and lock file at the top of `src/`. Keep the `Dockerfile` one
  level up, in the service folder.
- Config that belongs to one service lives in that service's folder, even when
  another container uses it.
- Persist data with bind mounts to `services/<service_name>/.volume`, not named
  volumes, so it is easy to find and delete.

## Dockerfile

Every service is built from its own Dockerfile. Do not use `image:` in the
compose file.

- **Upstream image without changes:** a one-line Dockerfile with a pinned tag.

  ```dockerfile
  FROM quay.io/lakekeeper/catalog:v0.15.3
  ```

- **Our own code:** build from `src/` with the Dockerfile in the parent folder.
  Python services follow the `python-slim-uv` skill. Frontends use a multi-stage
  build: `node:<major>-alpine` to build, then `nginx:<version>-alpine` to serve,
  with `nginx.conf` kept in `src/`.

Pin exact or minor versions (`postgres:18.3-alpine3.23`, `nginx:1.30-alpine`).
Never use `latest`. Check that a tag exists before using it.

## Compose service entry

Keep keys in this order and match the existing style:

```yaml
  lakekeeper:
    build: ./services/lakekeeper
    container_name: dlp_lakekeeper
    restart: always
    command: ["serve"]
    environment:
      - LAKEKEEPER__PG_ENCRYPTION_KEY=${LAKEKEEPER_ENCRYPTION_KEY:?set it in .env}
    ports:
      - "${LAKEKEEPER_PORT}:8181"
    healthcheck:
      test: ["CMD", "/home/nonroot/lakekeeper", "healthcheck"]
      interval: 5s
      timeout: 5s
      retries: 12
    depends_on:
      lakekeeper_migrate:
        condition: service_completed_successfully
    networks:
      - dlp_network
```

- **build:** `./services/<name>` for a Dockerfile-only service. For services with
  `src/`, use `src` as the context and `../Dockerfile`, so the build sees only
  the code.
- **container_name:** always `dlp_<service_name>`. The compose project is named
  `dlp` at the top of the file.
- **restart:** `always` for services that should keep running, `"no"` for
  one-shot jobs (see below).
- **environment:** list form (`- KEY=value`), not a map. Reach other services by
  their compose service name (`rustfs`, `catalog_db`) and container port, never
  `localhost` or a host port. Mark required secrets with
  `${VAR:?set it in .env}` so compose fails early when they are missing.
- **ports:** `"${<SERVICE>_PORT}:<container port>"`, quoted. The host port always
  comes from `.env`; the container port is fixed in the compose file.
- **volumes:** relative paths starting with `./services/`. Add `:ro` to config
  files and scripts the container only reads. Mount `src/` into the container
  only for services whose code reloads or is run by hand during development.
- **healthcheck:** add one to every long-running service that others wait for.
  Use a command the image already contains (`pg_isready`, `curl`, the app's own
  `healthcheck` command) with `interval: 5s`, `timeout: 5s`, `retries: 12`.
- **depends_on:** list the services this one connects to. When a service must
  wait until another is ready or a job has finished, use the map form with
  `condition: service_healthy` or `condition: service_completed_successfully`.
- **networks:** every service joins `dlp_network`, the single bridge network
  defined at the bottom of the file.

## One-shot jobs

Steps that must run before a service starts on every `docker compose up`, such
as database migrations, run as their own compose service that exits when done.
One-time setup that is kept afterwards, such as bootstrapping Lakekeeper or
creating a warehouse, is not a job: document it as steps in `README.md`
instead.

- Name it `<service>_<task>`: `lakekeeper_migrate`.
- Set `restart: "no"`. Services that need the job depend on it with
  `condition: service_completed_successfully`.
- The job runs on every `docker compose up`, so it must be safe to run again:
  check whether each step is already done and skip it.
- Keep any script it runs in its own service folder, copied in by the
  Dockerfile.
- A job that only needs a different command of another service's image, such as
  `migrate`, may share that service's `build:` folder.

## Environment variables

- Every variable used in `docker-compose.yml` has a line in `.env.example`,
  grouped by service with a blank line between groups.
- Prefix variables with the service name in upper case: `PGWEB_PORT`,
  `DATA_GENERATOR_MAX_ROWS`. Inside the container, map them to the short names
  the app reads (`MAX_ROWS=${DATA_GENERATOR_MAX_ROWS}`).
- Leave secrets empty in `.env.example` (`POSTGREST_DB_PASSWORD=`). Never commit
  `.env`.
- Give everything else a working default, so `cp .env.example .env` plus the
  passwords is enough to start.

## When adding or changing a service

1. Create `services/<service_name>/` with a `Dockerfile` (and `src/` if needed).
2. Add the service to `docker-compose.yml` following the entry above.
3. Add its variables to `.env.example`.
4. Update `README.md`: the services table (service, image, container, address),
   the resource tables, the configuration table, and a section on how to use it.
5. Check the file with `docker compose config --quiet`, then run
   `docker compose up -d --build <service_name>` and `docker compose ps`.
6. If the service writes data, confirm it lands in `services/<name>/.volume`
   and that git ignores it.
