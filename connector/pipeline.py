"""Orchestration: extract -> transform -> load -> checkpoint, one page at a time."""
import logging
from dataclasses import dataclass

from connector.extract import fetch_pages
from connector.transform import page_watermark, to_rows

log = logging.getLogger(__name__)


@dataclass
class RunStats:
    repo: str
    pages: int = 0
    fetched: int = 0
    written: int = 0
    checkpoint: str | None = None


def sync_repo(client, dest, repo, full_refresh=False, max_pages=None) -> RunStats:
    since = None if full_refresh else dest.get_checkpoint(repo)
    log.info("Syncing %s (since=%s)", repo, since or "beginning")
    stats = RunStats(repo=repo, checkpoint=since)

    for page in fetch_pages(client, repo, since, max_pages):
        stats.pages += 1
        stats.fetched += len(page)
        if not page:
            continue
        rows = to_rows(page, repo)
        watermark = page_watermark(page)
        dest.write_page(repo, rows, watermark)
        stats.written += len(rows)
        stats.checkpoint = watermark
        log.info("%s page %d: fetched=%d written=%d checkpoint=%s",
                 repo, stats.pages, len(page), len(rows), watermark)

    log.info("Done %s: pages=%d fetched=%d written=%d",
             repo, stats.pages, stats.fetched, stats.written)
    return stats
