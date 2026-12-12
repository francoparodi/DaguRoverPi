"""Skid-steer drivetrain of the Dagu rover: four DC motors on a 4-channel controller.

Each channel has its own direction (DIR) line; speed is set by two PWM lines,
one shared by the right-hand channels (1 and 3) and one by the left-hand
channels (2 and 4). Turning on the spot is done by running the two sides in
opposite directions.
"""

from __future__ import annotations

import enum
import logging
import threading
from dataclasses import dataclass

from dagurover.hardware import GPIO

logger = logging.getLogger(__name__)

PWM_FREQUENCY_HZ = 50


class Command(str, enum.Enum):
    STOP = "STOP"
    FORWARD = "FORWARD"
    BACKWARD = "BACKWARD"
    CLOCKWISE = "CLOCKWISE"
    COUNTERCLOCKWISE = "COUNTERCLOCKWISE"


# (left side forward?, right side forward?) for every moving command.
_SIDE_DIRECTIONS = {
    Command.FORWARD: (True, True),
    Command.BACKWARD: (False, False),
    Command.CLOCKWISE: (True, False),
    Command.COUNTERCLOCKWISE: (False, True),
}


@dataclass(frozen=True)
class MotorPins:
    """BCM pin numbers of the motor controller inputs."""

    right_rear_dir: int = 5  # channel 1
    left_rear_dir: int = 16  # channel 2
    right_front_dir: int = 6  # channel 3
    left_front_dir: int = 17  # channel 4
    right_pwm: int = 12  # channels 1 and 3
    left_pwm: int = 18  # channels 2 and 4


@dataclass(frozen=True)
class DriveState:
    command: Command
    power: int


class Drivetrain:
    """Thread-safe motor control.

    Front and rear motors of the same side are mounted facing opposite
    directions, so "forward" drives the front DIR line high and the rear one
    low.
    """

    def __init__(self, pins: MotorPins = MotorPins()) -> None:
        self.pins = pins
        self._lock = threading.Lock()
        self._left_pwm = None
        self._right_pwm = None
        self._command = Command.STOP
        self._power = 0

    @property
    def state(self) -> DriveState:
        with self._lock:
            return DriveState(self._command, self._power)

    def setup(self) -> None:
        """Configure the pins and start PWM with the motors stopped (idempotent)."""
        with self._lock:
            if self._left_pwm is not None:
                return
            GPIO.setwarnings(False)
            GPIO.setmode(GPIO.BCM)
            for pin in self._dir_pins():
                GPIO.setup(pin, GPIO.OUT, initial=GPIO.LOW)
            GPIO.setup(self.pins.left_pwm, GPIO.OUT)
            GPIO.setup(self.pins.right_pwm, GPIO.OUT)
            self._left_pwm = GPIO.PWM(self.pins.left_pwm, PWM_FREQUENCY_HZ)
            self._right_pwm = GPIO.PWM(self.pins.right_pwm, PWM_FREQUENCY_HZ)
            self._left_pwm.start(0)
            self._right_pwm.start(0)
            logger.info("Drivetrain ready on pins %s", self.pins)

    def execute(self, command: Command) -> DriveState:
        """Apply a movement command and return the new state."""
        with self._lock:
            self._require_setup()
            # Always stop before changing direction to protect the motors and gearboxes.
            self._apply_duty_cycle(0)
            if command is not Command.STOP:
                left_forward, right_forward = _SIDE_DIRECTIONS[command]
                self._set_side(self.pins.left_front_dir, self.pins.left_rear_dir, left_forward)
                self._set_side(self.pins.right_front_dir, self.pins.right_rear_dir, right_forward)
                self._apply_duty_cycle(self._power)
            self._command = command
            logger.info("Drive command %s at %s%%", command.value, self._power)
            return DriveState(self._command, self._power)

    def set_power(self, power: int) -> DriveState:
        """Set the speed as a percentage; applied immediately if the rover is moving."""
        if not 0 <= power <= 100:
            raise ValueError(f"power must be between 0 and 100, got {power}")
        with self._lock:
            self._require_setup()
            self._power = power
            if self._command is not Command.STOP:
                self._apply_duty_cycle(power)
            return DriveState(self._command, self._power)

    def stop(self) -> None:
        """Emergency stop; safe to call at any time, even before setup."""
        with self._lock:
            if self._left_pwm is not None:
                self._apply_duty_cycle(0)
            self._command = Command.STOP

    def cleanup(self) -> None:
        self.stop()
        with self._lock:
            if self._left_pwm is None:
                return
            self._left_pwm.stop()
            self._right_pwm.stop()
            GPIO.cleanup([*self._dir_pins(), self.pins.left_pwm, self.pins.right_pwm])
            self._left_pwm = self._right_pwm = None

    def _dir_pins(self) -> tuple[int, ...]:
        p = self.pins
        return (p.right_rear_dir, p.left_rear_dir, p.right_front_dir, p.left_front_dir)

    def _require_setup(self) -> None:
        if self._left_pwm is None:
            raise RuntimeError("Drivetrain.setup() must be called first")

    def _set_side(self, front_pin: int, rear_pin: int, forward: bool) -> None:
        GPIO.output(front_pin, GPIO.HIGH if forward else GPIO.LOW)
        GPIO.output(rear_pin, GPIO.LOW if forward else GPIO.HIGH)

    def _apply_duty_cycle(self, duty_cycle: int) -> None:
        self._left_pwm.ChangeDutyCycle(duty_cycle)
        self._right_pwm.ChangeDutyCycle(duty_cycle)
