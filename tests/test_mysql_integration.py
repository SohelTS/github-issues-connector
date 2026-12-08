import os

import pytest

from connector.destinations import MySQLDestination
from connector.transform import to_rows
from tests.conftest import make_issue

pytestmark = pytest.mark.skipif(not os.getenv("MYSQL_TEST_HOST"),
                                reason="MYSQL_TEST_HOST not set")


@pytest.fixture
def mysql_dest():
    d = MySQLDestination(
        os.environ["MYSQL_TEST_HOST"], int(os.getenv("MYSQL_TEST_PORT", "3306")),
        os.getenv("MYSQL_TEST_USER", "connector"),
        os.getenv("MYSQL_TEST_PASSWORD", "connector"),
        os.getenv("MYSQL_TEST_DB", "connector"))
    d.init_schema()
    cur = d.conn.cursor()
    cur.execute("DELETE FROM issues WHERE repo = 'it/test'")
    cur.execute("DELETE FROM sync_state WHERE repo = 'it/test'")
    d.conn.commit()
    yield d
    d.close()


def test_upsert_is_idempotent_and_updates(mysql_dest):
    rows = to_rows([make_issue(1, "2026-01-01T00:00:00Z"),
                    make_issue(2, "2026-01-02T00:00:00Z", closed="2026-01-03T00:00:00Z")], "it/test")
    mysql_dest.write_page("it/test", rows, "2026-01-02T00:00:00Z")
    mysql_dest.write_page("it/test", rows, "2026-01-02T00:00:00Z")
    assert mysql_dest.count_issues("it/test") == 2
    assert mysql_dest.get_checkpoint("it/test") == "2026-01-02T00:00:00Z"

    rows[0]["title"] = "Edited"
    mysql_dest.write_page("it/test", rows, "2026-01-05T00:00:00Z")
    cur = mysql_dest.conn.cursor()
    cur.execute("SELECT title FROM issues WHERE id = 1")
    assert cur.fetchone()[0] == "Edited"
    cur.close()
    assert mysql_dest.get_checkpoint("it/test") == "2026-01-05T00:00:00Z"
