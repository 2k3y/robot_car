import threading

import config


class MotorBusyError(Exception):
    """Мотор уже крутится (для API это 409)."""


class MotorService:
    """L1: крутит один мотор заданное время."""

    def __init__(self, engine):
        self.engine = engine
        self.timers = {}  # motor_id -> таймер, который остановит мотор

    def run(self, motor_id, duty_percent, duration_s, direction="forward"):
        if motor_id not in config.MOTORS:
            raise KeyError(f"нет мотора {motor_id}")  # 404
        if not config.MIN_DUTY_PERCENT <= duty_percent <= config.MAX_DUTY_PERCENT:
            raise ValueError("duty_percent должен быть от 30 до 100")
        if not 0 < duration_s <= config.MAX_DURATION_S:
            raise ValueError("время больше лимита")  # 400
        if direction not in ("forward", "backward"):
            raise ValueError("direction: forward или backward")
        if self.is_running(motor_id):
            raise MotorBusyError(f"мотор {motor_id} уже крутится")

        self.engine.drive(motor_id, direction, duty_percent / 100)

        # через duration_s секунд мотор остановится сам
        timer = threading.Timer(duration_s, self._finish, args=[motor_id])
        timer.daemon = True
        self.timers[motor_id] = timer
        timer.start()

    def run_all(self, duty_percent, duration_s, direction="forward"):
        #TODO проверка что есть что запускать
        if not config.MIN_DUTY_PERCENT <= duty_percent <= config.MAX_DUTY_PERCENT:
            raise ValueError("duty_percent должен быть от 30 до 100")
        if not 0 < duration_s <= config.MAX_DURATION_S:
            raise ValueError("время больше лимита")  # 400
        if direction not in ("forward", "backward"):
            raise ValueError("direction: forward или backward")
        if self.is_running():
            raise MotorBusyError(f"моторы уже крутятся")

        self.engine.drive_all(direction, duty_percent / 100)

        for motor in config.MOTORS.keys():
            # через duration_s секунд мотор остановится сам
            timer = threading.Timer(duration_s, self._finish, args=[motor])
            timer.daemon = True
            self.timers[motor] = timer
            timer.start()

    def stop(self):
        """Останавливает все моторы."""
        for timer in self.timers.values():
            timer.cancel()
        self.timers.clear()
        self.engine.stop()

    def is_running(self, motor_id=None):
        """Без motor_id: крутится ли хоть один мотор."""
        if motor_id is None:
            return bool(self.timers)
        return motor_id in self.timers

    def is_running_by_id(self, motor_id):
        """Проверка крутится ли мотор"""
        return motor_id in self.timers

    def _finish(self, motor_id):
        self.engine.stop(motor_id)
        self.timers.pop(motor_id, None)