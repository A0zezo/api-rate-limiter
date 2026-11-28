from fastapi.testclient import TestClient

import app as app_module

app_module.limiter = __import__("ratelimit").SlidingWindow(limit=3, window_seconds=60)
client = TestClient(app_module.app)


def test_health_not_limited():
    for _ in range(10):
        assert client.get("/health").status_code == 200


def test_api_returns_429_after_limit():
    headers = {"X-API-Key": "client-1"}
    codes = [client.get("/api/work", headers=headers).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


def test_429_has_retry_after_and_keys_are_separate():
    h1 = {"X-API-Key": "a"}
    h2 = {"X-API-Key": "b"}
    for _ in range(3):
        client.get("/api/work", headers=h1)
    r = client.get("/api/work", headers=h1)
    assert r.status_code == 429
    assert int(r.headers["Retry-After"]) >= 1
    assert client.get("/api/work", headers=h2).status_code == 200


def test_remaining_header_counts_down():
    h = {"X-API-Key": "countdown"}
    remaining = [client.get("/api/work", headers=h).headers["X-RateLimit-Remaining"] for _ in range(3)]
    assert remaining == ["2", "1", "0"]
