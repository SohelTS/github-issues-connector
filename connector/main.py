import argparse
import logging
import sys

from connector.client import ApiError, GitHubClient
from connector.config import Settings
from connector.destinations import MySQLDestination, SQLiteDestination
from connector.pipeline import sync_repo

log = logging.getLogger("connector")


def build_destination(kind, s: Settings):
    if kind == "mysql":
        return MySQLDestination(s.mysql_host, s.mysql_port, s.mysql_user,
                                s.mysql_password, s.mysql_database)
    return SQLiteDestination(s.sqlite_path)


def parse_args(argv):
    p = argparse.ArgumentParser(description="Sync GitHub Issues into a database.")
    p.add_argument("--repo", action="append", required=True,
                   help="owner/name; repeat for several repos")
    p.add_argument("--dest", choices=["sqlite", "mysql"], default="sqlite")
    p.add_argument("--full-refresh", action="store_true",
                   help="ignore the saved checkpoint and re-read everything")
    p.add_argument("--max-pages", type=int, default=None, help="stop after N pages (testing)")
    p.add_argument("--log-level", default="INFO")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    logging.basicConfig(level=args.log_level.upper(),
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = Settings.from_env()
    client = GitHubClient(token=settings.github_token, base_url=settings.github_api_url)
    dest = build_destination(args.dest, settings)
    failures = 0
    try:
        dest.init_schema()
        for repo in args.repo:
            try:
                sync_repo(client, dest, repo, args.full_refresh, args.max_pages)
            except ApiError as exc:
                failures += 1
                log.error("Sync failed for %s: %s", repo, exc)
        log.info("Rows in destination: %d", dest.count_issues())
    finally:
        dest.close()
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
