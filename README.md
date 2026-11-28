# api-rate-limiter

Per-client rate limiting for a FastAPI service, with two algorithms and an injectable clock so
the behaviour is unit-testable instead of timing-dependent.

```
pip install -r requirements.txt
python demo.py
python -m pytest -q      # 9 passed, 1 warning in 0.27s
uvicorn app:app --reload # real server on :8000
```

## What is here

- `ratelimit.py`
  - `TokenBucket(rate, capacity)` allows bursts up to `capacity` and refills at `rate` per second.
  - `SlidingWindow(limit, window_seconds)` is a strict "N per window" counter with no burst credit.
  - Both return `Decision(allowed, remaining, retry_after)` and are keyed per client, guarded by a lock.
  - `clock` is injectable, so tests advance time instead of sleeping.
- `app.py` FastAPI app: `/api/*` is limited per `X-API-Key` (falls back to client IP), `/health` is not.
  Allowed responses carry `X-RateLimit-Limit` / `X-RateLimit-Remaining`; blocked ones return `429`
  with a `Retry-After` header in whole seconds.

## Real output (`python demo.py`, limit 5 per 10s)

```
limit: 5 requests / 10s per X-API-Key

 #  path      key     status  remaining  retry-after
 1  /api/work demo       200          4  -
 2  /api/work demo       200          3  -
 3  /api/work demo       200          2  -
 4  /api/work demo       200          1  -
 5  /api/work demo       200          0  -
 6  /api/work demo       429          -  10
 7  /api/work demo       429          -  10

separate key still allowed: status=200 remaining=4
/health (not limited) status=200
/health (not limited) status=200
/health (not limited) status=200

429 body: {'detail': 'rate limit exceeded', 'limit': 5, 'window_seconds': 10.0}
```

## Why both algorithms

A token bucket lets a client spend a burst it has saved up, which is what you want for a public
API with spiky clients. A sliding window is what you want when the contract says "5 per 10
seconds" and a burst of 5 followed by another 5 a millisecond later would be a violation. The
demo uses the sliding window because its behaviour is easier to read off the numbers.

## Limits

- State is in-process. With N workers you get roughly N times the limit; move the counters to
  Redis (same interface, `INCR` + `EXPIRE`, or a Lua script) before running more than one process.
- `client.host` behind a proxy is the proxy address, so set `X-API-Key` (or read
  `X-Forwarded-For` from a trusted proxy) in production.
- Memory grows with the number of distinct keys; nothing evicts idle keys yet.

## Files

| file | purpose |
| --- | --- |
| `ratelimit.py` | TokenBucket, SlidingWindow, Decision |
| `app.py` | FastAPI app and limiting middleware |
| `demo.py` | 7 requests from one key, then a second key, printed above |
| `tests/test_ratelimit.py` | algorithm behaviour with a fake clock |
| `tests/test_app.py` | 429 path, headers, per-key isolation |
