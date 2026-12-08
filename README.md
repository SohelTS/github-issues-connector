# GitHub Issues Connector

[![CI](../../actions/workflows/ci.yml/badge.svg)](../../actions/workflows/ci.yml)

A fault-tolerant connector that syncs GitHub Issues into a database (SQLite or MySQL).
It is built to run unattended: it retries transient failures, respects rate limits, never
creates duplicates, and resumes from where it stopped after a crash.

## Why

Naive API-to-DB scripts break in production: they miss records on paginated APIs, crash on
temporary errors or rate limits, create duplicates when re-run, and reload everything every time.
This project handles each of those cases explicitly.

## Architecture

```
GitHub REST API
      |  token auth, pagination (Link header), retry/backoff, rate-limit waits
      v
  extract.py ──> transform.py ──> destinations.py (SQLite | MySQL)
                  flatten JSON,     upsert rows + save checkpoint
                  skip PRs, dates   in ONE transaction per page
      ^                                        |
      └────── sync_state.last_synced_at <──────┘   (incremental sync)
```

| File | Responsibility |
|---|---|
| `connector/client.py` | HTTP client: auth, retries with exponential backoff, rate-limit handling |
| `connector/extract.py` | Paginated extraction as a generator (constant memory) |
| `connector/transform.py` | Flatten JSON, filter pull requests, normalise timestamps |
| `connector/destinations.py` | `Destination` interface with SQLite and MySQL implementations |
| `connector/pipeline.py` | Orchestration, one page at a time |
| `connector/main.py` | CLI; exits non-zero on failure for schedulers |

## Design decisions

- **Idempotent loads.** Upserts (`ON CONFLICT` / `ON DUPLICATE KEY UPDATE`) keyed on the issue id, so re-running never duplicates and edited issues are updated in place.
- **Incremental sync.** Each run reads only issues updated since the saved checkpoint (`since=`), not the whole history.
- **Atomic checkpointing.** Rows and the checkpoint for a page are committed in one transaction. A crash can never leave data loaded with a stale checkpoint, or the reverse. Progress up to the last committed page is kept.
- **Checkpoint = newest `updated_at` seen**, not wall-clock time, so records updated during a run are not skipped. Results are sorted `updated ASC`, which makes per-page checkpoints safe.
- **Inclusive `since`.** The boundary record is re-read each run; harmless because loads are idempotent.
- **Selective retries.** Retries 429/5xx and network errors with exponential backoff; honours `Retry-After` and `X-RateLimit-Reset`; fails fast on 401/403/404 so misconfiguration is visible immediately.
- **Pull requests filtered.** GitHub's issues endpoint also returns PRs; they are excluded, but still advance the checkpoint.
- **Pluggable destinations.** SQLite for zero-setup runs and tests, MySQL for production.

## Run it

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # add GITHUB_TOKEN (read-only, public repos)

# SQLite (no setup)
python -m connector --repo pallets/flask

# MySQL
docker compose up -d
python -m connector --repo pallets/flask --dest mysql
```

Options: `--repo` (repeatable), `--dest sqlite|mysql`, `--full-refresh`, `--max-pages N`, `--log-level`.

Run it twice: the second run reads only changed issues and adds zero duplicates.

## Tests

```bash
pytest -v                                   # unit + end-to-end (no network, no DB server needed)
MYSQL_TEST_HOST=127.0.0.1 pytest -v         # also runs the MySQL integration test
```

Covered: pagination, retry/backoff, rate-limit sleeping, `Retry-After`, fail-fast errors,
network errors, PR filtering, null fields, idempotent re-runs, incremental sync, resume after a
mid-run failure, PR-only pages, and a full CLI run against a local fake (flaky) GitHub server.
CI runs the suite on every push.

## Known limitations

- Deleted or transferred issues are not detected (the API does not report them via `since`).
- Repos are synced sequentially, one at a time; no concurrency yet.
- Comments, events and timelines are not extracted, only issues.
- Checkpoint granularity is one page (up to 100 issues).

## Possible extensions

Concurrent repo syncs, a comments stream, schema-change detection, metrics/alerting on failures, a scheduler (cron/Airflow).
