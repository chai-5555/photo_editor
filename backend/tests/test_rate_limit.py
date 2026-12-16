import app.rate_limit as rl
from app.rate_limit import SlidingWindowLimiter


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def test_allow_blocks_after_limit_then_window_slides():
    clock = FakeClock()
    lim = SlidingWindowLimiter(clock=clock)
    assert [lim.allow("login:1.1.1.1", 2, 60) for _ in range(3)] == [True, True, False]
    clock.now = 60.0
    assert lim.allow("login:1.1.1.1", 2, 60) is True


def test_would_allow_is_read_only_and_record_counts():
    clock = FakeClock()
    lim = SlidingWindowLimiter(clock=clock)
    assert lim.would_allow("fail", 2, 10) is True
    lim.record("fail", 10)
    lim.record("fail", 10)
    assert lim.would_allow("fail", 2, 10) is False
    lim.reset("fail")
    assert lim.would_allow("fail", 2, 10) is True


def test_expired_keys_pruned_when_key_count_exceeds_max(monkeypatch):
    monkeypatch.setattr(rl, "MAX_KEYS", 2)
    clock = FakeClock()
    lim = SlidingWindowLimiter(clock=clock)
    lim.allow("a", 1, 10)
    lim.allow("b", 1, 10)
    clock.now = 4000.0
    lim.allow("c", 1, 10)
    assert len(lim._events) <= 2


def test_key_count_is_hard_capped_when_all_keys_are_fresh(monkeypatch):
    monkeypatch.setattr(rl, "MAX_KEYS", 2)
    clock = FakeClock()
    lim = SlidingWindowLimiter(clock=clock)
    assert lim.allow("a", 10, 10)
    assert lim.allow("b", 10, 10)
    assert lim.allow("c", 10, 10)
    assert len(lim._events) <= 2
    assert "c" in lim._events


def test_global_prune_uses_each_keys_own_window(monkeypatch):
    monkeypatch.setattr(rl, "MAX_KEYS", 2)
    clock = FakeClock()
    lim = SlidingWindowLimiter(clock=clock)
    lim.allow("short", 1, 10)
    lim.allow("long", 1, 3600)
    clock.now = 100.0
    lim.allow("c", 1, 10)
    assert "short" not in lim._events
