"""Exercise the limiter through FastAPI's TestClient (no server, no network)."""
from fastapi.testclient import TestClient

import app as app_module
from ratelimit import SlidingWindow

app_module.limiter = SlidingWindow(limit=5, window_seconds=10)
client = TestClient(app_module.app)

print("limit: 5 requests / 10s per X-API-Key\n")
print(f"{'#':>2}  {'path':<10}{'key':<8}{'status':>6}  {'remaining':>9}  retry-after")
for i in range(1, 8):
    r = client.get("/api/work", headers={"X-API-Key": "demo"})
    print(f"{i:>2}  {'/api/work':<10}{'demo':<8}{r.status_code:>6}  "
          f"{r.headers.get('X-RateLimit-Remaining','-'):>9}  {r.headers.get('Retry-After','-')}")

other = client.get("/api/work", headers={"X-API-Key": "other"})
print(f"\nseparate key still allowed: status={other.status_code} "
      f"remaining={other.headers.get('X-RateLimit-Remaining')}")

for i in range(3):
    h = client.get("/health")
    print(f"/health (not limited) status={h.status_code}")

print(f"\n429 body: {client.get('/api/work', headers={'X-API-Key': 'demo'}).json()}")
