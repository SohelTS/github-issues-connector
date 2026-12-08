# GitHub Issues Connector

![CI](https://github.com/SohelTS/github-issues-connector/actions/workflows/ci.yml/badge.svg)

A Python connector that copies GitHub Issues into my own database (SQLite or MySQL) using the GitHub REST API. I built it to learn how data connectors work: pagination, retries, rate limits, and syncing only what changed.

## How it works

```
GitHub API -> extract.py -> transform.py -> destinations.py (SQLite / MySQL)
                                                  |
                                      saves rows + a checkpoint together
```

1. `client.py` calls the API with a token, retries on temporary errors, and waits when rate-limited.
2. `extract.py` reads the issues 100 at a time by following the "next page" link.
3. `transform.py` removes pull requests and keeps the fields I need (number, title, state, author, labels, dates).
4. `destinations.py` upserts the rows and saves a checkpoint in one transaction.
5. On the next run, only issues updated after the checkpoint are fetched.

## Results

Ran it on `pallets/click`: 3,552 items fetched across 36 pages, 1,830 issues stored. A second run fetched 1 item and added no duplicates.

## Run it

```bash
python -m venv venv
venv\Scripts\activate            # Mac/Linux: source venv/bin/activate
python -m pip install -r requirements.txt
copy .env.example .env           # Mac/Linux: cp .env.example .env
```
Add a GitHub token to `.env` (without one, GitHub allows only 60 requests/hour).

```bash
# SQLite, no setup needed
python -m connector --repo pallets/click

# MySQL
docker compose up -d
python -m connector --repo pallets/click --dest mysql
```

Options: `--repo` (repeatable), `--dest sqlite|mysql`, `--full-refresh`, `--max-pages N`.

## Tests

```bash
python -m pytest -v
```
Covers pagination, retries, rate limits, pull request filtering, duplicate-free re-runs, incremental sync, and resuming after a failure. CI runs them on every push.
