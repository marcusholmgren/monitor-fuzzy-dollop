# monitor-fuzzy-dollop
Experimental API for collecting IoT readings


## How to Run

1. Start the stack in the background:
```bash
  docker compose up -d --build
```

2. Verify services and health check:
```bash
  docker compose ps
  curl http://localhost:8000/health   # liveness: process is up
  curl http://localhost:8000/ready    # readiness: database reachable (503 if not)
```

The app waits up to `POOL_OPEN_TIMEOUT` seconds (default 30) for the database at
startup and exits if it is unreachable.

3. Stop the stack:
```bash
  docker compose down
```

## Run without Docker

```bash
  uv run monitor-fuzzy-dollop   # reads DATABASE_URL, HOST, PORT from env or .env
```

## Ingestion limits

All timestamps (`recorded_at`, `start_date`, `end_date`) must include a UTC offset,
`recorded_at` must not be before 1970-01-01T00:00:00Z, and `metric_value` must be a
finite number. Requests over these limits are rejected;
each is configurable through an environment variable:

| Setting | Default | Response when exceeded |
|---|---|---|
| `MAX_BATCH_SIZE` (readings per POST) | 5000 | 422 |
| `MAX_METADATA_BYTES` (per reading, JSON) | 4096 | 422 |
| `MAX_REQUEST_BYTES` (request body) | 10 MiB | 413 |
| `MAX_UPLOAD_BYTES` (zip upload body, `POST /api/v1/ingest/files`) | 100 MiB | 413 |

## Test

  Run pytest:
```bash
  uv run pytest -v
```

## Database Initialization

Reading ids are UUIDv7 values derived from each reading's `recorded_at` (see
[ADR-001](docs/adr-001.md)), and the schema enforces this with a CHECK constraint.
A database volume created before this change must be recreated:
`docker compose down -v && docker compose up -d --build`.

- The official PostgreSQL container runs all .sql files found in /docker-entrypoint-initdb.d/ in alphabetical order during first-time database cluster initialization.
- Because schema.sql precedes seed.sql alphabetically, the tables, constraints, and indexes are created first, followed immediately by the initial seed records.
