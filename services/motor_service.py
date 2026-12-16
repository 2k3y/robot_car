import threading

import config


class MotorBusyError(Exception):
    """Мотор уже крутится."""


class MotorService:
    """L1: управляет моторами заданное время."""

    def __init__(self, engine, motor_ids):

        self.engine = engine
        self.motor_ids = tuple(motor_ids)

        if not self.motor_ids:
            raise ValueError("В БД не найдены моторы")

        self.timers = {}

    def run(
        self,
        motor_id,
        duty_percent,
        duration_s,
        direction="forward"
    ):

        if motor_id not in self.motor_ids:
            raise KeyError(f"Нет мотора {motor_id}")

        if not (
            config.MIN_DUTY_PERCENT
            <= duty_percent
            <= config.MAX_DUTY_PERCENT
        ):
            raise ValueError(
                "duty_percent должен быть от 30 до 100"
            )

        if not 0 < duration_s <= config.MAX_DURATION_S:
            raise ValueError("Время больше лимита")

        if direction not in ("forward", "backward"):
            raise ValueError(
                "direction: forward или backward"
            )

        if self.is_running(motor_id):
            raise MotorBusyError(
                f"Мотор {motor_id} уже крутится"
            )

        self.engine.drive(
            motor_id,
            direction,
            duty_percent / 100
        )

        timer = threading.Timer(
            duration_s,
            self._finish,
            args=[motor_id]
        )

        timer.daemon = True
        self.timers[motor_id] = timer
        timer.start()

    def run_all(
        self,
        duty_percent,
        duration_s,
        direction="forward"
    ):

        if not self.motor_ids:
            raise ValueError("Нет моторов")

        if not (
            config.MIN_DUTY_PERCENT
            <= duty_percent
            <= config.MAX_DUTY_PERCENT
        ):
            raise ValueError(
                "duty_percent должен быть от 30 до 100"
            )

        if not 0 < duration_s <= config.MAX_DURATION_S:
            raise ValueError("Время больше лимита")

        if direction not in ("forward", "backward"):
            raise ValueError(
                "direction: forward или backward"
            )

        if self.is_running():
            raise MotorBusyError("Моторы уже крутятся")

        self.engine.drive_all(
            direction,
            duty_percent / 100
        )

        for motor_id in self.motor_ids:

            timer = threading.Timer(
                duration_s,
                self._finish,
                args=[motor_id]
            )

            timer.daemon = True
            self.timers[motor_id] = timer
            timer.start()

    def stop(self):

        for timer in self.timers.values():
            timer.cancel()

        self.timers.clear()
        self.engine.stop()

    def is_running(self, motor_id=None):

        if motor_id is None:
            return bool(self.timers)

        return motor_id in self.timers

    def is_running_by_id(self, motor_id):

        return motor_id in self.timers

    def _finish(self, motor_id):

        self.engine.stop(motor_id)
        self.timers.pop(motor_id, None)

    #Метод для установки безопасного шима
    def set_side_duty(self, side, duty_percent, direction="forward"):
        if side not in ("left", "right"):
            raise ValueError("Сторона только left или right")

        if direction not in ("forward", "backward"):
            raise ValueError("Направление только forward или backward")

        duty_percent = max(config.MIN_DUTY_PERCENT, min(duty_percent, config.MAX_DUTY_PERCENT))
        self.engine.drive_side(side, direction, duty_percent/100)
        return duty_percent
