from ratelimit import SlidingWindow, TokenBucket


class FakeClock:
    def __init__(self, t: float = 1000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t

    def advance(self, dt: float) -> None:
        self.t += dt


def test_sliding_window_allows_then_blocks():
    c = FakeClock()
    rl = SlidingWindow(limit=3, window_seconds=10, clock=c)
    assert [rl.allow("a").allowed for _ in range(3)] == [True, True, True]
    blocked = rl.allow("a")
    assert blocked.allowed is False
    assert blocked.retry_after == 10.0
    c.advance(10.1)
    assert rl.allow("a").allowed is True


def test_sliding_window_is_per_key():
    c = FakeClock()
    rl = SlidingWindow(limit=1, window_seconds=5, clock=c)
    assert rl.allow("a").allowed
    assert not rl.allow("a").allowed
    assert rl.allow("b").allowed


def test_token_bucket_bursts_then_refills():
    c = FakeClock()
    tb = TokenBucket(rate=1.0, capacity=3, clock=c)
    assert all(tb.allow("k").allowed for _ in range(3))
    d = tb.allow("k")
    assert d.allowed is False and 0.9 < d.retry_after <= 1.0
    c.advance(2.0)
    assert tb.allow("k").allowed
    assert tb.allow("k").allowed
    assert not tb.allow("k").allowed


def test_token_bucket_cost():
    c = FakeClock()
    tb = TokenBucket(rate=1.0, capacity=10, clock=c)
    assert tb.allow("k", cost=8).remaining == 2
    assert not tb.allow("k", cost=5).allowed


def test_invalid_config():
    for kwargs in ({"rate": 0, "capacity": 1}, {"rate": 1, "capacity": 0}):
        try:
            TokenBucket(**kwargs)
        except ValueError:
            continue
        raise AssertionError("expected ValueError")
