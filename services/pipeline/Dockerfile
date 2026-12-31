FROM astral/uv:0.14-python3.14-trixie-slim
ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_DEV=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=0 \
    HOME=/tmp \
    DBT_SEND_ANONYMOUS_USAGE_STATS=false \
    DBT_TARGET_PATH=/tmp/dbt/target \
    DBT_LOG_PATH=/tmp/dbt/logs
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-project
ENV PATH="/opt/venv/bin:$PATH"
# DuckDB extensions for dbt, installed now so the container needs no downloads.
RUN python -c "import duckdb; c = duckdb.connect(config={'extension_directory': '/opt/duckdb'}); [c.install_extension(e) for e in ('httpfs', 'avro', 'iceberg')]"
COPY . .
USER nobody
CMD ["python", "main.py", "loop"]
