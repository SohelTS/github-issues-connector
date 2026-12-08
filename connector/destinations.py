import sqlite3
from abc import ABC, abstractmethod

COLUMNS = ["id", "repo", "number", "title", "state", "author",
           "labels", "created_at", "updated_at", "closed_at"]


class Destination(ABC):
    @abstractmethod
    def init_schema(self): ...

    @abstractmethod
    def get_checkpoint(self, repo): ...

    @abstractmethod
    def write_page(self, repo, rows, checkpoint): ...

    @abstractmethod
    def count_issues(self, repo=None): ...

    @abstractmethod
    def close(self): ...


class SQLiteDestination(Destination):
    def __init__(self, path):
        self.conn = sqlite3.connect(path)

    def init_schema(self):
        with self.conn:
            self.conn.executescript("""
                CREATE TABLE IF NOT EXISTS issues (
                    id INTEGER PRIMARY KEY, repo TEXT NOT NULL, number INTEGER NOT NULL,
                    title TEXT, state TEXT, author TEXT, labels TEXT,
                    created_at TEXT, updated_at TEXT, closed_at TEXT);
                CREATE INDEX IF NOT EXISTS idx_issues_repo_updated ON issues(repo, updated_at);
                CREATE TABLE IF NOT EXISTS sync_state (
                    repo TEXT PRIMARY KEY, last_synced_at TEXT NOT NULL);
            """)

    def get_checkpoint(self, repo):
        row = self.conn.execute(
            "SELECT last_synced_at FROM sync_state WHERE repo = ?", (repo,)).fetchone()
        return row[0] if row else None

    def write_page(self, repo, rows, checkpoint):
        cols = ", ".join(COLUMNS)
        params = ", ".join(f":{c}" for c in COLUMNS)
        updates = ", ".join(f"{c}=excluded.{c}" for c in COLUMNS if c != "id")
        with self.conn:  # one transaction: commit on success, rollback on error
            if rows:
                self.conn.executemany(
                    f"INSERT INTO issues ({cols}) VALUES ({params}) "
                    f"ON CONFLICT(id) DO UPDATE SET {updates}", rows)
            self.conn.execute(
                "INSERT INTO sync_state (repo, last_synced_at) VALUES (?, ?) "
                "ON CONFLICT(repo) DO UPDATE SET last_synced_at=excluded.last_synced_at",
                (repo, checkpoint))

    def count_issues(self, repo=None):
        q, args = "SELECT COUNT(*) FROM issues", ()
        if repo:
            q, args = q + " WHERE repo = ?", (repo,)
        return self.conn.execute(q, args).fetchone()[0]

    def close(self):
        self.conn.close()


class MySQLDestination(Destination):
    def __init__(self, host, port, user, password, database):
        import mysql.connector  
        self.conn = mysql.connector.connect(
            host=host, port=port, user=user, password=password,
            database=database, charset="utf8mb4", autocommit=False)

    def init_schema(self):
        cur = self.conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS issues (
                id BIGINT PRIMARY KEY, repo VARCHAR(255) NOT NULL, number INT NOT NULL,
                title TEXT, state VARCHAR(20), author VARCHAR(100), labels JSON,
                created_at DATETIME, updated_at DATETIME, closed_at DATETIME NULL,
                INDEX idx_issues_repo_updated (repo, updated_at)
            ) CHARACTER SET utf8mb4""")
        cur.execute("""
            CREATE TABLE IF NOT EXISTS sync_state (
                repo VARCHAR(255) PRIMARY KEY, last_synced_at VARCHAR(40) NOT NULL
            )""")
        self.conn.commit()
        cur.close()

    def get_checkpoint(self, repo):
        cur = self.conn.cursor()
        cur.execute("SELECT last_synced_at FROM sync_state WHERE repo = %s", (repo,))
        row = cur.fetchone()
        cur.close()
        self.conn.commit()
        return row[0] if row else None

    def write_page(self, repo, rows, checkpoint):
        cols = ", ".join(COLUMNS)
        params = ", ".join(f"%({c})s" for c in COLUMNS)
        updates = ", ".join(f"{c}=VALUES({c})" for c in COLUMNS if c != "id")
        cur = self.conn.cursor()
        try:
            if rows:
                cur.executemany(
                    f"INSERT INTO issues ({cols}) VALUES ({params}) "
                    f"ON DUPLICATE KEY UPDATE {updates}", rows)
            cur.execute(
                "INSERT INTO sync_state (repo, last_synced_at) VALUES (%s, %s) "
                "ON DUPLICATE KEY UPDATE last_synced_at=VALUES(last_synced_at)",
                (repo, checkpoint))
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        finally:
            cur.close()

    def count_issues(self, repo=None):
        cur = self.conn.cursor()
        if repo:
            cur.execute("SELECT COUNT(*) FROM issues WHERE repo = %s", (repo,))
        else:
            cur.execute("SELECT COUNT(*) FROM issues")
        n = cur.fetchone()[0]
        cur.close()
        self.conn.commit()
        return n

    def close(self):
        self.conn.close()
