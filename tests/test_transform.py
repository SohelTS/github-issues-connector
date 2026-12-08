from connector.transform import page_watermark, parse_ts, to_rows
from tests.conftest import make_issue


def test_parse_ts():
    assert parse_ts("2026-01-05T10:00:00Z") == "2026-01-05 10:00:00"
    assert parse_ts(None) is None


def test_pull_requests_are_filtered_out():
    items = [make_issue(1, "2026-01-02T00:00:00Z"),
             make_issue(2, "2026-01-03T00:00:00Z", pr=True)]
    rows = to_rows(items, "o/r")
    assert [r["id"] for r in rows] == [1]


def test_null_closed_at_and_deleted_user_are_handled():
    rows = to_rows([make_issue(1, "2026-01-02T00:00:00Z", user=None)], "o/r")
    assert rows[0]["closed_at"] is None
    assert rows[0]["author"] is None
    assert rows[0]["labels"] == '["bug"]'


def test_watermark_includes_pull_requests():
    items = [make_issue(1, "2026-01-02T00:00:00Z"),
             make_issue(2, "2026-01-09T00:00:00Z", pr=True)]
    assert page_watermark(items) == "2026-01-09T00:00:00Z"
    assert page_watermark([]) is None
