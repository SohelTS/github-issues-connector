import time

import pytest
import requests
import responses

from connector.client import ApiError
from tests.conftest import URL


@responses.activate
def test_retries_on_500_with_backoff(client, sleeps):
    responses.add(responses.GET, URL, status=500)
    responses.add(responses.GET, URL, json=[], status=200)
    assert client.get(URL).status_code == 200
    assert sleeps == [1]


@responses.activate
def test_sleeps_until_rate_limit_reset(client, sleeps):
    reset = int(time.time()) + 5
    responses.add(responses.GET, URL, status=403,
                  headers={"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": str(reset)})
    responses.add(responses.GET, URL, json=[], status=200)
    client.get(URL)
    assert len(sleeps) == 1 and 1 <= sleeps[0] <= 6


@responses.activate
def test_honours_retry_after_header(client, sleeps):
    responses.add(responses.GET, URL, status=429, headers={"Retry-After": "7"})
    responses.add(responses.GET, URL, json=[], status=200)
    client.get(URL)
    assert sleeps == [7]


@responses.activate
def test_404_fails_fast_without_retry(client, sleeps):
    responses.add(responses.GET, URL, status=404)
    with pytest.raises(ApiError):
        client.get(URL)
    assert sleeps == []


@responses.activate
def test_plain_403_is_not_retried(client, sleeps):
    responses.add(responses.GET, URL, status=403)
    with pytest.raises(ApiError):
        client.get(URL)
    assert sleeps == []


@responses.activate
def test_network_error_is_retried(client, sleeps):
    responses.add(responses.GET, URL, body=requests.ConnectionError("boom"))
    responses.add(responses.GET, URL, json=[], status=200)
    assert client.get(URL).status_code == 200
    assert len(sleeps) == 1


@responses.activate
def test_gives_up_after_max_retries(client):
    responses.add(responses.GET, URL, status=503)
    with pytest.raises(ApiError):
        client.get(URL)
    assert len(responses.calls) == 3
