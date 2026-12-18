from typing import ClassVar

import gpiozero
import pytest

import config
from hardware.ultrasonic import GpioUltrasonic


class SpyDistanceSensor:
    calls: ClassVar[list] = []

    def __init__(self, **kwargs):
        SpyDistanceSensor.calls.append(kwargs)
        self.distance = 0.25

    def close(self):
        pass


@pytest.fixture(autouse=True)
def spy_sensor(monkeypatch):
    SpyDistanceSensor.calls = []
    monkeypatch.setattr(gpiozero, "DistanceSensor", SpyDistanceSensor)


def test_queue_len_from_config():
    sensor = GpioUltrasonic(trigger=14, echo=4)
    kwargs = SpyDistanceSensor.calls[0]
    assert kwargs["queue_len"] == config.ULTRASONIC_QUEUE_LEN
    assert "min_distance" not in kwargs  # gpiozero 2.0.1 не принимает
    assert sensor.distance_cm() == pytest.approx(25.0)


@pytest.mark.parametrize("bad", [0, -1, 2.5, "3"])
def test_bad_queue_len(bad):
    with pytest.raises(ValueError, match="ULTRASONIC_QUEUE_LEN"):
        GpioUltrasonic(trigger=14, echo=4, queue_len=bad)
