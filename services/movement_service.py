import logging
import threading
import time
from datetime import datetime
from pathlib import Path

import config
from control.model import STEP_CM, control, delta_to_duty, estimate_psi, predict
from models.movement import Movement
from services.motor_service import MotorBusyError
from services.run_logger import RunLogger

logger = logging.getLogger(__name__)

# Сюда пишутся CSV-логи заездов вдоль стены
LOG_DIR = Path(__file__).resolve().parents[1] / "logs"


class MovementBusyError(Exception):
    """Машинка уже едет (для API это 409)."""


class ObstacleTooCloseError(Exception):
    """Впереди мало места (для API это 400)."""


class CalibrationUnavailableError(Exception):
    """Для такой скорости нет калибровки (для API это 422)."""


class MovementService:
    """L2: обычная езда по скорости и езда вдоль стены.

    Одновременно идёт только одно движение. Само движение крутится
    в отдельном потоке, а start() / start_follow_wall() сразу возвращают запись.
    """

    def __init__(
        self,
        motor_service,
        ultrasonic,
        servo,
        movement_repository,
        calibration_service,
        car_repository,
        session_factory,
    ):
        self.motor_service = motor_service
        self.ultrasonic = ultrasonic
        self.servo = servo
        self.repository = movement_repository
        self.calibration = calibration_service
        self.car_repository = car_repository
        self.session_factory = session_factory

        # Старт, стоп и итог движения не мешают друг другу
        self._lock = threading.RLock()
        # После стопа поток уже не подаст ШИМ
        self._pwm_lock = threading.Lock()
        self._thread = None
        self._stop_requested = threading.Event()
        # Номер текущего движения в БД
        self._current_id = None
        self._status = "IDLE"
        self._started = None

        # Езда вдоль стены
        self.log_dir = LOG_DIR
        self.last_log_path = None
        # В тестах подменяются, чтобы не ждать реальное время
        self._sleep = time.sleep
        self._clock = time.monotonic

    # ---------- Обычная езда ----------

    def start(self, direction, angular_speed, distance_m=None, duration_s=None):
        """Поехать с угловой скоростью колёс angular_speed (рад/с).

        Указывается ровно одно: distance_m (сколько проехать) или duration_s (сколько ехать).
        """
        with self._lock:
            if self.status() == "MOVING":
                raise MovementBusyError("Машинка уже едет")
            if direction not in ("forward", "backward"):
                raise ValueError("direction: forward или backward")
            if (distance_m is None) == (duration_s is None):
                raise ValueError("Укажите ровно одно: distance_m или duration_s")
            if angular_speed <= 0:
                raise ValueError("angular_speed должен быть больше нуля")
            if duration_s is not None and not 0 < duration_s <= config.MAX_DURATION_S:
                raise ValueError("Время должно быть от 0 до 30 секунд")

            # Скорость машинки, м/с: угловая скорость × радиус колеса (в БД он в мм)
            car = self.car_repository.get()
            speed = angular_speed * (car.wheel_radius / 1000.0)
            if speed <= 0:
                raise ValueError("Расчётная скорость должна быть положительной")

            # Из пути считаем время, из времени — путь
            if distance_m is not None:
                if distance_m <= 0:
                    raise ValueError("distance_m должен быть больше нуля")
                duration_s = distance_m / speed
                if duration_s > config.MAX_DURATION_S:
                    raise ValueError("Длительность движения превышает 30 секунд")
            else:
                distance_m = speed * duration_s

            # ШИМ для этой скорости берём из таблицы калибровки
            try:
                duty = self.calibration.duty_for(speed)
            except ValueError as exc:
                raise CalibrationUnavailableError(str(exc)) from exc
            duty = round(duty, 2)
            if not config.MIN_DUTY_PERCENT <= duty <= config.MAX_DUTY_PERCENT:
                raise CalibrationUnavailableError(
                    f"Калибровка дала PWM {duty:.1f}%, вне рабочего диапазона"
                )

            # Вперёд едем, только если впереди хватает места: путь + запас
            if direction == "forward":
                self.servo.set_angle(config.SERVO_CENTER_ANGLE)
                time.sleep(config.SERVO_SETTLE_S)
                self.servo.detach()
                distance_cm = self.ultrasonic.distance_cm()
                if distance_cm <= distance_m * 100 + config.OBSTACLE_STOP_CM:
                    raise ObstacleTooCloseError(
                        f"Недостаточно места: {distance_cm:.1f} см"
                    )

            movement = self.repository.create(
                Movement(
                    car_id=car.id,
                    direction=direction,
                    speed=speed,
                    target_distance=distance_m,
                    target_duration=duration_s,
                    status="RUNNING",
                )
            )
            self._current_id = movement.id
            self._status = "MOVING"
            self._started = time.monotonic()
            self._stop_requested = threading.Event()

            # Моторы сами остановятся по своему таймеру через duration_s
            try:
                self.motor_service.run_all(duty, duration_s, direction)
            except Exception:
                self.repository.finish(movement.id, "FAILED", "ERROR", 0)
                self._status = "ERROR"
                self._current_id = None
                raise

            self._thread = threading.Thread(
                target=self._watch,
                args=(movement.id, direction, duration_s, self._stop_requested),
                daemon=True,
            )
            self._thread.start()
            return movement

    def _watch(self, movement_id, direction, duration_s, stop_event):
        """Поток обычной езды: каждые 0,1 с проверяем время, стоп и препятствие."""
        started = time.monotonic()
        status = "DONE"
        reason = "COMPLETED"
        try:
            while time.monotonic() - started < duration_s:
                if stop_event.is_set():
                    status = "STOPPED"
                    reason = "USER"
                    break
                if (
                    direction == "forward"
                    and self.ultrasonic.distance_cm() < config.OBSTACLE_STOP_CM
                ):
                    status = "STOPPED"
                    reason = "OBSTACLE"
                    break
                stop_event.wait(config.DISTANCE_CHECK_INTERVAL_S)
        except Exception:
            status = "FAILED"
            reason = "ERROR"
        finally:
            # Моторы останавливаем в любом случае, даже при ошибке
            self.motor_service.stop()
            elapsed = time.monotonic() - started
            with self._lock:
                if self._current_id == movement_id:
                    self.repository.finish(movement_id, status, reason, elapsed)
                    self._current_id = None
                    if status == "FAILED":
                        self._status = "ERROR"
                    else:
                        self._status = "IDLE"

    # ---------- Общее ----------

    def stop(self):
        """Остановить любое движение. Можно вызывать сколько угодно раз."""
        # Под локом: поток не подаст ШИМ после этой точки
        with self._pwm_lock:
            self._stop_requested.set()
        self.motor_service.stop()
        # Ждём, пока поток допишет итог: иначе новое движение могло бы стартовать раньше
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.0)

    def status(self):
        """IDLE — стоит, MOVING — едет, ERROR — последнее движение закончилось ошибкой."""
        # Поток уже закончился, а статус ещё не обновился: значит, стоим
        thread_alive = self._thread is not None and self._thread.is_alive()
        if self._status == "MOVING" and not thread_alive:
            return "IDLE"
        return self._status

    def get(self, movement_id):
        return self.repository.get(movement_id)

    # ---------- Езда вдоль стены (стена слева) ----------

    def start_follow_wall(self, duration_s):
        """Ехать вдоль стены duration_s секунд. Сама езда идёт в потоке _follow_wall."""
        with self._lock:
            if self.status() == "MOVING":
                raise MovementBusyError("Машинка уже едет")
            if self.motor_service.is_running():
                raise MotorBusyError("Моторы уже крутятся")
            if not 0 < duration_s <= config.MAX_DURATION_S:
                raise ValueError(
                    f"duration_s должен быть больше 0 и не более {config.MAX_DURATION_S}"
                )

            car = self.car_repository.get()

            # Поворачиваем датчик на стену и отпускаем серво
            self.servo.set_angle(config.SERVO_WALL_ANGLE)
            self._sleep(config.SERVO_SETTLE_S)
            self.servo.detach()

            # Имя лога с миллисекундами: два заезда в одну секунду не перезапишут друг друга
            now = datetime.now()
            path = (
                Path(self.log_dir)
                / f"wall_{now:%Y%m%d_%H%M%S}_{now.microsecond // 1000:03d}.csv"
            )
            run_log = RunLogger(path)

            try:
                movement = self.repository.create(
                    Movement(
                        car_id=car.id,
                        direction="forward",
                        speed=config.MODEL_V_CM_S / 100,
                        target_distance=None,
                        target_duration=duration_s,
                        status="RUNNING",
                    )
                )
            except Exception:
                run_log.close()
                raise

            self.last_log_path = path
            self._current_id = movement.id
            self._status = "MOVING"
            self._started = self._clock()
            self._stop_requested = threading.Event()

            self._thread = threading.Thread(
                target=self._follow_wall,
                args=(movement.id, duration_s, self._stop_requested, run_log),
                daemon=True,
            )
            self._thread.start()
            return movement

    def _follow_wall(self, movement_id, duration_s, stop_event, run_log):
        """Поток езды вдоль стены: цикл, а в конце — стоп, лог и итог в БД."""
        started = self._clock()
        status = "DONE"
        reason = "COMPLETED"
        try:
            status, reason = self._wall_loop(started, duration_s, stop_event, run_log)
        except Exception:
            logger.exception("Ошибка в цикле езды вдоль стены")
            status = "FAILED"
            reason = "ERROR"
        finally:
            elapsed = self._clock() - started
            # Каждое действие отдельно: если одно упадёт, остальные всё равно выполнятся
            try:
                self.motor_service.stop()
            except Exception:
                logger.exception("Не удалось остановить моторы после езды вдоль стены")
            try:
                run_log.close()
            except Exception:
                logger.exception("Не удалось закрыть лог езды вдоль стены")
            try:
                with self._lock:
                    if self._current_id == movement_id:
                        self.repository.finish(movement_id, status, reason, elapsed)
                        self._current_id = None
                        if status == "FAILED":
                            self._status = "ERROR"
                        else:
                            self._status = "IDLE"
            except Exception:
                logger.exception("Не удалось записать итог езды вдоль стены")

    def _wall_loop(self, started, duration_s, stop_event, run_log):
        """Каждые 0,1 с: замер -> ошибка и курс -> команда поворота -> ШИМ сторон.

        Возвращает (status, stop_reason).
        """
        step = 0
        last_good = None  # последний нормальный замер, см
        steps_since_good = 1  # сколько шагов прошло с него
        bad_in_row = 0  # сколько сбойных замеров подряд

        while True:
            step_started = self._clock()
            t_s = step_started - started

            if t_s >= duration_s:
                return "DONE", "COMPLETED"
            if stop_event.is_set():
                return "STOPPED", "USER"

            d = self.ultrasonic.distance_cm()

            # Слишком близко к стене — стоп сразу
            if d < config.WALL_MIN_CM:
                logger.warning(
                    "Стена потеряна: %.1f см (допустимо %s..%s), стоп",
                    d,
                    config.WALL_MIN_CM,
                    config.WALL_MAX_CM,
                )
                return "STOPPED", "WALL_LOST"
            # Первый замер уже слишком далеко — стены нет
            if last_good is None and d > config.WALL_MAX_CM:
                logger.warning(
                    "Стена потеряна: %.1f см (допустимо %s..%s), стоп",
                    d,
                    config.WALL_MIN_CM,
                    config.WALL_MAX_CM,
                )
                return "STOPPED", "WALL_LOST"

            # Нормальный ли замер?
            if last_good is None:
                good = True  # первый замер сравнивать не с чем
            elif d > config.WALL_MAX_CM:
                good = False  # слишком далеко: стена пропала или сбой
            elif abs(d - last_good) > STEP_CM * steps_since_good:
                good = False  # так быстро вбок машинка не ездит
            else:
                good = True

            if good:
                bad_in_row = 0
                e = d - config.WALL_TARGET_CM
                if last_good is None or steps_since_good > 1:
                    # Первый замер или первый после сбоя: курс считать не по чему
                    psi = 0.0
                else:
                    psi = estimate_psi(d, last_good)
            else:
                bad_in_row += 1
                if bad_in_row >= config.WALL_MAX_BAD_READINGS:
                    logger.warning(
                        "Сбойных замеров подряд: %s (последний %.1f см), стоп",
                        bad_in_row,
                        d,
                    )
                    return "STOPPED", "WALL_LOST"
                # Сбойный замер не используем: рулим по последнему нормальному
                e = last_good - config.WALL_TARGET_CM
                psi = 0.0

            delta = control(e, psi)
            left, right = delta_to_duty(delta)

            # Под локом: если уже нажали стоп, ШИМ не подаём
            with self._pwm_lock:
                if stop_event.is_set():
                    return "STOPPED", "USER"
                left = self.motor_service.set_side_duty("left", left)
                right = self.motor_service.set_side_duty("right", right)

            # Строка лога
            e_pred, _ = predict(e, psi, delta)
            if last_good is None:
                change = 0.0
            else:
                change = d - last_good
            run_log.log(
                step, t_s, d, e, change, psi, delta, e_pred, left, right, sensor_ok=good
            )

            step += 1
            if good:
                last_good = d
                steps_since_good = 1
            else:
                steps_since_good += 1

            # Ждём до конца шага: период считаем от начала шага
            remaining = config.MODEL_T_S - (self._clock() - step_started)
            if remaining > 0:
                self._sleep(remaining)
