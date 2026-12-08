import logging

log = logging.getLogger(__name__)

def fetch_pages(client, repo, since=None, max_pages=None):
    """one page (list of raw issue dicts) at a time.
    Sorted by updated ASC so a checkpoint can be saved after every page.
    """
    url = f"{client.base_url}/repos/{repo}/issues"
    params = {"state": "all", "per_page": 100, "sort": "updated", "direction": "asc"}
    if since:
        params["since"] = since

    pages = 0
    while url:
        resp = client.get(url, params=params)
        yield resp.json()
        pages += 1
        if max_pages and pages >= max_pages:
            log.info("Stopping after max_pages=%d", max_pages)
            return
        url = resp.links.get("next", {}).get("url")
        params = None  
