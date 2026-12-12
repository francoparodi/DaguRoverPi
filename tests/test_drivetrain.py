import pytest

from dagurover import gpio_stub
from dagurover.drivetrain import Command, Drivetrain, MotorPins

PINS = MotorPins()


@pytest.fixture
def drivetrain(monkeypatch):
    monkeypatch.setattr("dagurover.drivetrain.GPIO", gpio_stub)
    gpio_stub.cleanup()
    drivetrain = Drivetrain(PINS)
    drivetrain.setup()
    yield drivetrain
    drivetrain.cleanup()


def duty_cycles(drivetrain):
    return drivetrain._left_pwm.duty_cycle, drivetrain._right_pwm.duty_cycle


def side_levels(front, rear):
    return gpio_stub.input(front), gpio_stub.input(rear)


def test_starts_stopped(drivetrain):
    state = drivetrain.state
    assert state.command is Command.STOP
    assert duty_cycles(drivetrain) == (0, 0)


def test_requires_setup():
    with pytest.raises(RuntimeError):
        Drivetrain(PINS).execute(Command.FORWARD)


def test_setup_is_idempotent(drivetrain):
    left_pwm = drivetrain._left_pwm
    drivetrain.setup()
    assert drivetrain._left_pwm is left_pwm


@pytest.mark.parametrize(
    ("command", "left_forward", "right_forward"),
    [
        (Command.FORWARD, True, True),
        (Command.BACKWARD, False, False),
        (Command.CLOCKWISE, True, False),
        (Command.COUNTERCLOCKWISE, False, True),
    ],
)
def test_direction_lines(drivetrain, command, left_forward, right_forward):
    drivetrain.set_power(40)
    drivetrain.execute(command)

    forward, backward = (gpio_stub.HIGH, gpio_stub.LOW), (gpio_stub.LOW, gpio_stub.HIGH)
    assert side_levels(PINS.left_front_dir, PINS.left_rear_dir) == (
        forward if left_forward else backward
    )
    assert side_levels(PINS.right_front_dir, PINS.right_rear_dir) == (
        forward if right_forward else backward
    )
    assert duty_cycles(drivetrain) == (40, 40)
    assert drivetrain.state.command is command


def test_power_changes_apply_only_while_moving(drivetrain):
    drivetrain.set_power(30)
    assert duty_cycles(drivetrain) == (0, 0)

    drivetrain.execute(Command.FORWARD)
    drivetrain.set_power(70)
    assert duty_cycles(drivetrain) == (70, 70)
    assert drivetrain.state.power == 70


@pytest.mark.parametrize("power", [-1, 101])
def test_power_out_of_range(drivetrain, power):
    with pytest.raises(ValueError):
        drivetrain.set_power(power)


def test_stop(drivetrain):
    drivetrain.set_power(50)
    drivetrain.execute(Command.FORWARD)
    drivetrain.stop()
    assert duty_cycles(drivetrain) == (0, 0)
    assert drivetrain.state.command is Command.STOP


def test_stop_before_setup_is_harmless():
    Drivetrain(PINS).stop()


def test_cleanup_releases_pins(drivetrain):
    drivetrain.cleanup()
    assert PINS.left_pwm not in gpio_stub._pins
    assert PINS.right_front_dir not in gpio_stub._pins
    drivetrain.cleanup()  # second call is a no-op
