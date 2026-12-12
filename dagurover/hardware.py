"""Hardware access layer.

``GPIO`` is the real ``RPi.GPIO`` module when running on a Raspberry Pi and
:mod:`dagurover.gpio_stub` everywhere else, so the rest of the application
never needs to know which one it is talking to.
"""

try:
    import RPi.GPIO as GPIO

    ON_RASPBERRY_PI = True
except (ImportError, RuntimeError):  # RuntimeError: imported on a non-Pi Linux box
    from dagurover import gpio_stub as GPIO

    ON_RASPBERRY_PI = False

__all__ = ["GPIO", "ON_RASPBERRY_PI"]
