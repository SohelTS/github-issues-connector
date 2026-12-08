import json
from datetime import datetime

def parse_ts(value):
    """'2026-01-05T10:00:00Z' -> '2026-01-05 10:00:00' (None stays None)."""
    if not value:
        return None
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").strftime("%Y-%m-%d %H:%M:%S")


def to_rows(items, repo):
    rows = []
    for i in items:
        if "pull_request" in i:
            continue
        rows.append({
            "id": i["id"],
            "repo": repo,
            "number": i["number"],
            "title": i.get("title"),
            "state": i.get("state"),
            "author": (i.get("user") or {}).get("login"),  # deleted users come back null
            "labels": json.dumps([lb["name"] for lb in i.get("labels", [])]),
            "created_at": parse_ts(i.get("created_at")),
            "updated_at": parse_ts(i.get("updated_at")),
            "closed_at": parse_ts(i.get("closed_at")),
        })
    return rows


def page_watermark(items):
    """Newest updated_at on the page (raw ISO string, usable as `since`).

    Computed over ALL items, including PRs, so the checkpoint still advances
    on a page that contains only pull requests.
    """
    return max((i["updated_at"] for i in items), default=None)
