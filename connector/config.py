import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    github_token: str | None
    github_api_url: str
    sqlite_path: str
    mysql_host: str
    mysql_port: int
    mysql_user: str
    mysql_password: str
    mysql_database: str

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        return cls(
            github_token=os.getenv("GITHUB_TOKEN") or None,
            github_api_url=os.getenv("GITHUB_API_URL", "https://api.github.com"),
            sqlite_path=os.getenv("SQLITE_PATH", "connector.db"),
            mysql_host=os.getenv("MYSQL_HOST", "127.0.0.1"),
            mysql_port=int(os.getenv("MYSQL_PORT", "3306")),
            mysql_user=os.getenv("MYSQL_USER", "connector"),
            mysql_password=os.getenv("MYSQL_PASSWORD", "connector"),
            mysql_database=os.getenv("MYSQL_DATABASE", "connector"),
        )
