import pytest

from connector.client import GitHubClient
from connector.destinations import SQLiteDestination

REPO = "o/r"
URL = f"https://api.github.com/repos/{REPO}/issues"


def make_issue(id_, updated, pr=False, closed=None, user="alice"):
    issue = {
        "id": id_, "number": id_, "title": f"Issue {id_}", "state": "open",
        "user": {"login": user} if user else None,
        "labels": [{"name": "bug"}],
        "created_at": "2026-01-01T00:00:00Z", "updated_at": updated, "closed_at": closed,
    }
    if pr:
        issue["pull_request"] = {"url": "x"}
    return issue


def next_link(page):
    return {"Link": f'<{URL}?page={page}>; rel="next"'}


@pytest.fixture
def sleeps():
    return []


@pytest.fixture
def client(sleeps):
    # here it recordes instead of execution, also retry tests run instantly
    return GitHubClient(token="t", max_retries=3, sleep=sleeps.append)


@pytest.fixture
def dest(tmp_path):
    d = SQLiteDestination(str(tmp_path / "test.db"))
    d.init_schema()
    yield d
    d.close()
