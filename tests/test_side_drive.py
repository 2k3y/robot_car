import pytest

import config
from hardware.fake import FakeEngine
from models.component import Component
from services.component_service import ComponentValidationError, _motor_side
from services.motor_service import MotorService


@pytest.fixture
def engine():
    return FakeEngine(config.MOTORS)


def test_drive_side_drives_only_that_side(engine):
    engine.drive_side("left", "forward", 0.5)
    driven = {call[1] for call in engine.calls if call[0] == "drive"}
    assert driven == {1, 2}
    assert engine.side_duty == {"left": 50.0, "right": 0.0}


def test_drive_side_unknown_side(engine):
    with pytest.raises(ValueError):
        engine.drive_side("up", "forward", 0.5)


def test_drive_side_without_motors_of_side():
    only_left = {k: v for k, v in config.MOTORS.items() if v["side"] == "left"}
    with pytest.raises(ValueError):
        FakeEngine(only_left).drive_side("right", "forward", 0.5)


def test_stop_resets_side_duty(engine):
    engine.drive_side("right", "forward", 0.4)
    engine.stop()
    assert engine.side_duty == {"left": 0.0, "right": 0.0}


def test_set_side_duty_clamps_and_returns_percent(engine):
    motor = MotorService(engine, engine.motor_ids)
    assert motor.set_side_duty("left", 10) == config.MIN_DUTY_PERCENT
    assert engine.side_duty["left"] == pytest.approx(config.MIN_DUTY_PERCENT)
    assert motor.set_side_duty("right", 150) == config.MAX_DUTY_PERCENT
    assert motor.set_side_duty("right", 55) == 55


@pytest.mark.parametrize("side, direction", [("up", "forward"), ("left", "sideways")])
def test_set_side_duty_bad_args(engine, side, direction):
    motor = MotorService(engine, engine.motor_ids)
    with pytest.raises(ValueError):
        motor.set_side_duty(side, 50, direction)


def test_motor_side_from_config():
    assert _motor_side(Component(id=1, type="motor", name="M1")) == "left"
    assert _motor_side(Component(id=4, type="motor", name="M4")) == "right"
    with pytest.raises(ComponentValidationError):
        _motor_side(Component(id=99, type="motor", name="лишний"))
