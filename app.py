"""FastAPI service with per-client rate limiting on /api/*.

Run:  uvicorn app:app --reload
Try:  for i in $(seq 1 12); do curl -s -o /dev/null -w '%{http_code} ' localhost:8000/api/work; done
"""
from __future__ import annotations

import os

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from ratelimit import SlidingWindow, TokenBucket

LIMIT = int(os.getenv("RATE_LIMIT", "5"))
WINDOW = float(os.getenv("RATE_WINDOW", "10"))

app = FastAPI(title="rate-limited API")
limiter = SlidingWindow(limit=LIMIT, window_seconds=WINDOW)
burst = TokenBucket(rate=LIMIT / WINDOW, capacity=LIMIT)


def client_key(request: Request) -> str:
    return request.headers.get("X-API-Key") or (request.client.host if request.client else "anon")


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    if not request.url.path.startswith("/api/"):
        return await call_next(request)
    decision = limiter.allow(client_key(request))
    if not decision.allowed:
        return JSONResponse(
            {"detail": "rate limit exceeded", "limit": LIMIT, "window_seconds": WINDOW},
            status_code=429,
            headers={"Retry-After": str(max(1, int(decision.retry_after + 0.999)))},
        )
    response = await call_next(request)
    response.headers["X-RateLimit-Limit"] = str(LIMIT)
    response.headers["X-RateLimit-Remaining"] = str(decision.remaining)
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/work")
def work():
    return {"result": 42}
