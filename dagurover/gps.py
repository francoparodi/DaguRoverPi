"""GPS position tracking with a u-blox NEO-6M on the Raspberry Pi UART."""

from __future__ import annotations

import logging
import random
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import time as dtime
from functools import reduce

import pynmea2

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Fix:
    """A position fix; coordinates are signed decimal degrees (south/west negative)."""

    timestamp: dtime | None
    latitude: float
    longitude: float
    altitude: float | None
    satellites: int
    quality: int

    @property
    def has_position(self) -> bool:
        return self.quality > 0

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "altitude": self.altitude,
            "satellites": self.satellites,
            "quality": self.quality,
            "hasPosition": self.has_position,
        }


def parse_fix(sentence: str) -> Fix | None:
    """Return a :class:`Fix` for a valid GGA sentence, ``None`` for anything else."""
    sentence = sentence.strip()
    if not sentence.startswith("$") or sentence[3:6] != "GGA":
        return None
    try:
        message = pynmea2.parse(sentence, check=True)
    except pynmea2.ParseError:
        return None
    return Fix(
        timestamp=message.timestamp,
        latitude=message.latitude,
        longitude=message.longitude,
        altitude=message.altitude,
        satellites=int(message.num_sats or 0),
        quality=int(message.gps_qual or 0),
    )


def _with_checksum(body: str) -> str:
    checksum = reduce(lambda acc, char: acc ^ ord(char), body, 0)
    return f"${body}*{checksum:02X}"


def simulated_sentences(
    latitude: float = 45.6037, longitude: float = 9.9661, seed=None
) -> Iterator[str]:
    """Yield one GGA sentence per second, wandering around a starting point."""
    rnd = random.Random(seed)
    while True:
        latitude += rnd.uniform(-0.00005, 0.00005)
        longitude += rnd.uniform(-0.00005, 0.00005)
        lat_deg, lon_deg = int(abs(latitude)), int(abs(longitude))
        lat = f"{lat_deg:02d}{(abs(latitude) - lat_deg) * 60:07.4f}"
        lon = f"{lon_deg:03d}{(abs(longitude) - lon_deg) * 60:07.4f}"
        now = time.strftime("%H%M%S", time.gmtime())
        body = (
            f"GPGGA,{now}.00,{lat},{'N' if latitude >= 0 else 'S'},{lon},"
            f"{'E' if longitude >= 0 else 'W'},1,08,1.0,{250 + rnd.uniform(-2, 2):.1f},M,48.0,M,,"
        )
        yield _with_checksum(body)


class GpsTracker:
    """Read NMEA lines on a background thread and keep the latest fix.

    The serial stream must be drained continuously, otherwise the receive
    buffer fills up and fixes become stale; ``on_fix`` is called for every
    new fix with a position.
    """

    def __init__(
        self,
        read_line: Callable[[], str | None],
        on_fix: Callable[[Fix], None] | None = None,
        simulated: bool = False,
    ) -> None:
        self._read_line = read_line
        self._on_fix = on_fix
        self.simulated = simulated
        self._lock = threading.Lock()
        self._latest: Fix | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def latest(self) -> Fix | None:
        with self._lock:
            return self._latest

    def process(self, line: str) -> Fix | None:
        """Parse one line and update the state; returns the fix if there was one."""
        fix = parse_fix(line)
        if fix is None:
            return None
        with self._lock:
            self._latest = fix
        if fix.has_position and self._on_fix is not None:
            try:
                self._on_fix(fix)
            except Exception:
                logger.exception("GPS fix handler failed")
        return fix

    def start(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="gps", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2)
            self._thread = None

    def _run(self) -> None:
        while not self._stop.is_set():
            line = self._read_line()
            if line is None:
                return
            if line:
                self.process(line)


def serial_line_reader(port: str, baudrate: int = 9600) -> Callable[[], str]:
    """Open ``port`` and return a function reading one decoded line from it."""
    import serial

    connection = serial.Serial(port, baudrate=baudrate, timeout=1)

    def read_line() -> str:
        return connection.readline().decode("ascii", errors="replace")

    return read_line


def simulated_line_reader(interval: float = 1.0, seed=None) -> Callable[[], str]:
    sentences = simulated_sentences(seed=seed)

    def read_line() -> str:
        time.sleep(interval)
        return next(sentences)

    return read_line
