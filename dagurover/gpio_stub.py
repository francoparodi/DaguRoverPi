"""In-memory stand-in for ``RPi.GPIO``.

It implements the subset of the ``RPi.GPIO`` API used by this project so the
application can run, and be tested, on a machine that is not a Raspberry Pi.
Pin state is kept in module-level dictionaries; :func:`simulate_edge` lets
tests fire the callbacks registered with :func:`add_event_detect`.
"""

from __future__ import annotations

from collections.abc import Callable

BOARD = 10
BCM = 11
OUT = 0
IN = 1
LOW = 0
HIGH = 1
PUD_OFF = 20
PUD_DOWN = 21
PUD_UP = 22
RISING = 31
FALLING = 32
BOTH = 33

_mode: int | None = None
_pins: dict[int, dict[str, int]] = {}
_callbacks: dict[int, Callable[[int], None]] = {}


def setwarnings(flag: bool) -> None:
    """Accept and ignore the warnings flag."""


def setmode(mode: int) -> None:
    """Select the pin numbering scheme (``BOARD`` or ``BCM``)."""
    global _mode
    _mode = mode


def getmode() -> int | None:
    """Return the numbering scheme previously selected with :func:`setmode`."""
    return _mode


def setup(channel: int, direction: int, pull_up_down: int = PUD_OFF, initial: int = LOW) -> None:
    """Configure ``channel`` as an input or output pin."""
    _pins[channel] = {"direction": direction, "pull": pull_up_down, "value": initial}


def output(channel: int, value: int) -> None:
    """Drive an output pin to ``value``."""
    _pins.setdefault(channel, {"direction": OUT, "pull": PUD_OFF, "value": LOW})["value"] = value


def input(channel: int) -> int:  # noqa: A001 - mirrors the real API
    """Return the last value written to, or simulated on, ``channel``."""
    return _pins.get(channel, {}).get("value", LOW)


def add_event_detect(
    channel: int,
    edge: int,  # noqa: ARG001 - mirrors the real API
    callback: Callable[[int], None] | None = None,
    bouncetime: int = 0,  # noqa: ARG001 - mirrors the real API
) -> None:
    """Register ``callback`` to be invoked when an edge is detected on ``channel``."""
    if callback is not None:
        _callbacks[channel] = callback


def remove_event_detect(channel: int) -> None:
    """Unregister the edge callback of ``channel``."""
    _callbacks.pop(channel, None)


def cleanup(channel: int | list[int] | tuple[int, ...] | None = None) -> None:
    """Release one or more channels, or every channel when none is given."""
    global _mode
    if channel is None:
        _pins.clear()
        _callbacks.clear()
        _mode = None
        return
    for ch in channel if isinstance(channel, list | tuple) else (channel,):
        _pins.pop(ch, None)
        _callbacks.pop(ch, None)


def simulate_edge(channel: int) -> None:
    """Invoke the callback registered on ``channel`` as if an edge occurred."""
    callback = _callbacks.get(channel)
    if callback is not None:
        callback(channel)


class PWM:
    """Software PWM channel that only records the requested duty cycle."""

    def __init__(self, channel: int, frequency: float) -> None:
        self.channel = channel
        self.frequency = frequency
        self.duty_cycle = 0.0
        self.running = False

    def start(self, duty_cycle: float) -> None:
        self.duty_cycle = duty_cycle
        self.running = True

    def ChangeDutyCycle(self, duty_cycle: float) -> None:  # noqa: N802 - mirrors the real API
        self.duty_cycle = duty_cycle

    def ChangeFrequency(self, frequency: float) -> None:  # noqa: N802 - mirrors the real API
        self.frequency = frequency

    def stop(self) -> None:
        self.running = False
