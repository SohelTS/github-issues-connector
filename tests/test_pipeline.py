from urllib.parse import parse_qs, urlparse

import pytest
import responses

from connector.client import ApiError
from connector.extract import fetch_pages
from connector.pipeline import sync_repo
from tests.conftest import REPO, URL, make_issue, next_link

P1 = [make_issue(1, "2026-01-01T00:00:00Z"), make_issue(2, "2026-01-02T00:00:00Z")]
P2 = [make_issue(3, "2026-01-03T00:00:00Z"), make_issue(4, "2026-01-04T00:00:00Z", pr=True)]


def mock_two_pages():
    responses.add(responses.GET, URL, json=P1, headers=next_link(2))
    responses.add(responses.GET, URL, json=P2)


def query_of(call):
    return parse_qs(urlparse(call.request.url).query)


@responses.activate
def test_pagination_follows_link_header(client):
    mock_two_pages()
    pages = list(fetch_pages(client, REPO))
    assert [len(p) for p in pages] == [2, 2]
    assert query_of(responses.calls[1])["page"] == ["2"]


@responses.activate
def test_full_sync_loads_issues_and_skips_prs(client, dest):
    mock_two_pages()
    stats = sync_repo(client, dest, REPO)
    assert (stats.pages, stats.fetched, stats.written) == (2, 4, 3)
    assert dest.count_issues() == 3
    assert dest.get_checkpoint(REPO) == "2026-01-04T00:00:00Z"


@responses.activate
def test_rerun_is_idempotent(client, dest):
    mock_two_pages()
    sync_repo(client, dest, REPO)
    responses.reset()
    mock_two_pages()
    sync_repo(client, dest, REPO, full_refresh=True)  # it will replay the same data
    assert dest.count_issues() == 3  # no duplicates


@responses.activate
def test_second_run_is_incremental(client, dest):
    mock_two_pages()
    sync_repo(client, dest, REPO)
    responses.reset()
    changed = make_issue(3, "2026-02-01T00:00:00Z")
    changed["title"] = "Edited title"
    responses.add(responses.GET, URL, json=[changed])
    sync_repo(client, dest, REPO)
    assert query_of(responses.calls[0])["since"] == ["2026-01-04T00:00:00Z"]
    assert dest.count_issues() == 3  # updated in place, and there is no duplicated data
    title = dest.conn.execute("SELECT title FROM issues WHERE id=3").fetchone()[0]
    assert title == "Edited title"


@responses.activate
def test_failure_midway_keeps_progress_and_resumes(client, dest):
    responses.add(responses.GET, URL, json=P1, headers=next_link(2))
    responses.add(responses.GET, URL, status=500)  # here page 2 keeps failing
    with pytest.raises(ApiError):
        sync_repo(client, dest, REPO)
    assert dest.count_issues() == 2  # here page 1 was saved
    assert dest.get_checkpoint(REPO) == "2026-01-02T00:00:00Z"

    responses.reset()
    responses.add(responses.GET, URL, json=P2)
    sync_repo(client, dest, REPO)  # resumes from the checkpoint
    assert query_of(responses.calls[0])["since"] == ["2026-01-02T00:00:00Z"]
    assert dest.count_issues() == 3


@responses.activate
def test_pr_only_page_still_advances_checkpoint(client, dest):
    responses.add(responses.GET, URL, json=[make_issue(9, "2026-03-01T00:00:00Z", pr=True)])
    sync_repo(client, dest, REPO)
    assert dest.count_issues() == 0
    assert dest.get_checkpoint(REPO) == "2026-03-01T00:00:00Z"


@responses.activate
def test_max_pages_limits_requests(client, dest):
    mock_two_pages()
    stats = sync_repo(client, dest, REPO, max_pages=1)
    assert stats.pages == 1 and len(responses.calls) == 1
