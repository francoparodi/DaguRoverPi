"""Stop the rover when the pilot's browser stops sending heartbeats."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

logger = logging.getLogger(__name__)


class ConnectionWatchdog:
    """Call ``on_timeout`` once if no heartbeat arrives for ``timeout`` seconds.

    The watchdog is armed by the first heartbeat and disarmed when it fires,
    so an idle rover with no pilot connected does not trigger it repeatedly.
    A timeout of ``0`` disables it.
    """

    def __init__(
        self,
        on_timeout: Callable[[], None],
        timeout: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._on_timeout = on_timeout
        self.timeout = timeout
        self._clock = clock
        self._lock = threading.Lock()
        self._last_heartbeat: float | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def heartbeat(self) -> None:
        with self._lock:
            self._last_heartbeat = self._clock()

    @property
    def connected(self) -> bool:
        with self._lock:
            return self._last_heartbeat is not None

    def check(self) -> bool:
        """Fire ``on_timeout`` if the heartbeat is overdue; return whether it fired."""
        with self._lock:
            if self.timeout <= 0 or self._last_heartbeat is None:
                return False
            if self._clock() - self._last_heartbeat <= self.timeout:
                return False
            self._last_heartbeat = None
        logger.warning("No heartbeat for %ss: stopping the rover", self.timeout)
        self._on_timeout()
        return True

    def start(self, poll_interval: float = 0.5) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(
            target=self._run, args=(poll_interval,), name="watchdog", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join()
            self._thread = None

    def _run(self, poll_interval: float) -> None:
        while not self._stop.wait(poll_interval):
            self.check()
