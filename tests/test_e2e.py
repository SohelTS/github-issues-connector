import json
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

import pytest

from connector.main import main
from tests.conftest import make_issue

ISSUES = [make_issue(i, f"2026-01-{(i % 28) + 1:02d}T{i % 24:02d}:00:00Z", pr=(i % 10 == 0))
          for i in range(1, 121)]
ISSUES.sort(key=lambda x: x["updated_at"])


@pytest.fixture
def fake_github():
    state = {"failed_once": False, "since_seen": []}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            q = parse_qs(urlparse(self.path).query)
            if not state["failed_once"]:
                state["failed_once"] = True
                self.send_response(500); self.end_headers(); return
            since = q.get("since", [None])[0]
            state["since_seen"].append(since)
            data = [i for i in ISSUES if not since or i["updated_at"] >= since]
            page, size = int(q.get("page", ["1"])[0]), int(q.get("per_page", ["100"])[0])
            chunk = data[(page - 1) * size: page * size]
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            if page * size < len(data):
                host = f"http://127.0.0.1:{self.server.server_port}"
                self.send_header("Link", f'<{host}{urlparse(self.path).path}?page={page + 1}&per_page={size}'
                                         f'{"&since=" + since if since else ""}>; rel="next"')
            self.end_headers()
            self.wfile.write(json.dumps(chunk).encode())

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", state
    server.shutdown()


def test_cli_end_to_end(fake_github, tmp_path, monkeypatch):
    url, state = fake_github
    db = tmp_path / "e2e.db"
    monkeypatch.setenv("GITHUB_API_URL", url)
    monkeypatch.setenv("SQLITE_PATH", str(db))
    monkeypatch.setenv("GITHUB_TOKEN", "")
    monkeypatch.setattr("time.sleep", lambda s: None)  

    assert main(["--repo", "o/r"]) == 0
    expected = len([i for i in ISSUES if "pull_request" not in i])
    conn = sqlite3.connect(db)
    assert conn.execute("select count(*) from issues").fetchone()[0] == expected  # PRs excluded

    assert main(["--repo", "o/r"]) == 0  # second run is incremental
    assert conn.execute("select count(*) from issues").fetchone()[0] == expected  # no duplicates
    assert state["since_seen"][-1] is not None  # it is used to saved the checkpoint
