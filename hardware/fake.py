"""Фейковое железо для тестов и симуляции. Прод-код это не импортирует."""

import logging
import random

import config
from control.model import duty_to_delta, predict
from hardware.engine import side_motor_ids

logger = logging.getLogger(__name__)


class FakeEngine:
    """Моторы без GPIO. side_duty — текущий ШИМ сторон в процентах (0..100)."""

    def __init__(self, motors_config):
        self.motors_config = motors_config
        self.motor_ids = list(motors_config)
        self.side_duty = {"left": 0.0, "right": 0.0}
        self.calls: list[tuple] = []

    def drive(self, motor_id, direction, duty):
        self.calls.append(("drive", motor_id, direction, duty))
        logger.debug("[мотор %s] %s, ШИМ %.2f", motor_id, direction, duty)

    def drive_all(self, direction, duty):
        for motor_id in self.motor_ids:
            self.drive(motor_id, direction, duty)

    # duty от 0.0 до 1.0, как у GpioEngine
    def drive_side(self, side, direction, duty):
        for motor_id in side_motor_ids(self.motors_config, side):
            self.drive(motor_id, direction, duty)
        self.side_duty[side] = duty * 100

    def stop(self, motor_id=None):
        self.calls.append(("stop", motor_id))
        if motor_id is None:
            self.side_duty = {"left": 0.0, "right": 0.0}
        logger.debug("[моторы] стоп %s", "все" if motor_id is None else motor_id)

    def close(self):
        pass


class FakeUltrasonic:
    """Датчик, который всегда возвращает заданное расстояние."""

    def __init__(self, trigger=None, echo=None, distance=100):
        self.trigger = trigger
        self.echo = echo
        self.distance = distance

    def distance_cm(self):
        return self.distance


class FakeServo:
    def __init__(self, pin=None):
        self.pin = pin
        self.angle = None
        self.detached = False

    def set_angle(self, angle):
        self.angle = angle
        self.detached = False
        logger.debug("[серво] %s°", angle)

    def detach(self):
        self.detached = True
        logger.debug("[серво] отпущен")

    def close(self):
        pass


class SimWallUltrasonic:
    """Симуляция стены слева: каждый замер — шаг модели по текущему ШИМ сторон."""

    def __init__(self, engine, e0=8.0, noise_cm=0.3, seed=None):
        self.engine = engine
        self.e = e0
        self.psi = 0.0
        self.noise_cm = noise_cm
        self.rng = random.Random(seed)

    def distance_cm(self):
        left = self.engine.side_duty["left"]
        right = self.engine.side_duty["right"]
        # Моторы стоят — машинка не двигается
        if left or right:
            self.e, self.psi = predict(self.e, self.psi, duty_to_delta(left, right))
        return config.WALL_TARGET_CM + self.e + self.rng.gauss(0.0, self.noise_cm)
