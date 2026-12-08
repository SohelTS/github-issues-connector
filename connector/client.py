"""HTTP client: auth, retries with backoff, and rate-limit handling."""
import logging
import time

import requests

log = logging.getLogger(__name__)

RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class ApiError(Exception):
    """Raised when a request fails permanently or retries are exhausted."""


class GitHubClient:
    def __init__(self, token=None, max_retries=5, timeout=30, max_backoff=60,
                 sleep=time.sleep, session=None, base_url="https://api.github.com"):
        self.base_url = base_url.rstrip("/")
        self.session = session or requests.Session()
        self.session.headers.update({
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "github-issues-connector",
        })
        if token:
            self.session.headers["Authorization"] = f"Bearer {token}"
        else:
            log.warning("No GITHUB_TOKEN set: limited to 60 requests/hour")
        self.max_retries = max_retries
        self.timeout = timeout
        self.max_backoff = max_backoff
        self._sleep = sleep

    def get(self, url, params=None):
        for attempt in range(self.max_retries):
            try:
                resp = self.session.get(url, params=params, timeout=self.timeout)
            except (requests.ConnectionError, requests.Timeout) as exc:
                wait = self._backoff(attempt)
                log.warning("Network error (%s); retry in %ss", exc.__class__.__name__, wait)
                self._sleep(wait)
                continue

            if resp.status_code == 200:
                return resp

            wait = self._wait_for(resp, attempt)
            if wait is None:  # error (401, 404, plain 403...): it will fail fast
                raise ApiError(f"{resp.status_code} for {url}: {resp.text[:200]}")
            log.warning("HTTP %s; retry in %.0fs (attempt %d/%d)",
                        resp.status_code, wait, attempt + 1, self.max_retries)
            self._sleep(wait)

        raise ApiError(f"Gave up after {self.max_retries} attempts: {url}")

    def _backoff(self, attempt):
        return min(2 ** attempt, self.max_backoff)

    def _wait_for(self, resp, attempt):
        status = resp.status_code
        if status in (403, 429):
            retry_after = resp.headers.get("Retry-After")
            if retry_after and retry_after.isdigit():
                return int(retry_after)
            if resp.headers.get("X-RateLimit-Remaining") == "0":
                reset = int(resp.headers.get("X-RateLimit-Reset", "0"))
                return max(reset - time.time(), 1)
            if status == 403:
                return None
        if status in RETRYABLE_STATUS:
            return self._backoff(attempt)
        return None
