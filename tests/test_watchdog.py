from dagurover.watchdog import ConnectionWatchdog


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def make_watchdog(timeout=5):
    calls = []
    clock = FakeClock()
    watchdog = ConnectionWatchdog(lambda: calls.append(clock.now), timeout, clock)
    return watchdog, clock, calls


def test_not_armed_until_first_heartbeat():
    watchdog, clock, calls = make_watchdog()
    clock.now = 100
    assert not watchdog.check()
    assert not watchdog.connected
    assert calls == []


def test_fires_once_after_timeout():
    watchdog, clock, calls = make_watchdog()
    watchdog.heartbeat()
    clock.now = 5
    assert not watchdog.check()
    clock.now = 5.1
    assert watchdog.check()
    assert not watchdog.check()  # disarmed until the next heartbeat
    assert calls == [5.1]


def test_heartbeats_keep_it_quiet():
    watchdog, clock, calls = make_watchdog()
    for second in range(0, 30, 2):
        clock.now = second
        watchdog.heartbeat()
        watchdog.check()
    assert calls == []
    assert watchdog.connected


def test_zero_timeout_disables_it():
    watchdog, clock, calls = make_watchdog(timeout=0)
    watchdog.heartbeat()
    clock.now = 1000
    assert not watchdog.check()
    assert calls == []


def test_background_thread_starts_and_stops():
    watchdog, _clock, _calls = make_watchdog()
    watchdog.start(poll_interval=0.01)
    watchdog.start(poll_interval=0.01)  # idempotent
    watchdog.stop()
    assert watchdog._thread is None
