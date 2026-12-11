import threading
import time
import config


class MovementBusyError(Exception):
    """Машинка уже едет (для API это 409)."""

class ObstacleTooCloseError(Exception):
    """Препятствие слишком близко, ехать вперёд нельзя (для API это 400)."""

class MovementService:
    """L2: старт, стоп и остановка перед препятствием.

    Пока без калибровки: скорость задаётся сразу в процентах ШИМ.
    """
    def __init__(self, motor_service, ultrasonic, servo):
        self.motor_service = motor_service
        self.ultrasonic = ultrasonic
        self.servo = servo

        self._thread = None
        self._stop_requested = threading.Event()

    def start(self, direction, duty_percent, duration_s=None):
        """Поехать. Без duration_s едем до лимита MAX_DURATION_S."""
        if self.is_moving():
            raise MovementBusyError("Машинка уже едет")

        if duration_s is None:
            duration_s = config.MAX_DURATION_S
        duration_s = min(duration_s, config.MAX_DURATION_S)

        # Вперёд не трогаемся, если стена уже близко
        if direction == "forward":
            self.servo.set_angle(config.SERVO_CENTER_ANGLE)
            time.sleep(config.SERVO_SETTLE_S)
            self.servo.detach()
            distance = self.ultrasonic.distance_cm()
            if distance <= config.OBSTACLE_STOP_CM:
                raise ObstacleTooCloseError(f"До препятствия {distance:.0f} см")

        # Таймер моторов — страховка, если наш цикл вдруг упадёт
        self.motor_service.run_all(duty_percent, duration_s, direction)

        self._stop_requested.clear()
        self._thread = threading.Thread(
            target=self._watch,
            args=(direction, duration_s),
            daemon=True,
        )
        self._thread.start()

    def stop(self):
        """Остановиться. Работает всегда."""
        self._stop_requested.set()
        self.motor_service.stop()

    def is_moving(self):
        return self._thread is not None and self._thread.is_alive()

    def _watch(self, direction, duration_s):
        """Каждые 0,1 с: вышло ли время, нажали ли стоп, нет ли стены."""
        started = time.monotonic()

        try:
            while time.monotonic() - started < duration_s:
                if self._stop_requested.is_set():
                    break

                if direction == "forward":
                    if self.ultrasonic.distance_cm() <= config.OBSTACLE_STOP_CM:
                        print("Препятствие, стоп")
                        break

                time.sleep(config.DISTANCE_CHECK_INTERVAL_S)
        finally:
            # Моторы останавливаем в любом случае, даже при ошибке
            self.motor_service.stop()

