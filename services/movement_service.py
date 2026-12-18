import logging
import threading
import time
from datetime import datetime
from pathlib import Path

import config
from control.model import control, delta_to_duty, estimate_psi, is_plausible, predict
from models.movement import Movement
from services.motor_service import MotorBusyError
from services.run_logger import RunLogger

logger = logging.getLogger(__name__)
LOG_DIR = Path(__file__).resolve().parents[1] / 'logs'

class MovementBusyError(Exception): pass
class ObstacleTooCloseError(Exception): pass
class CalibrationUnavailableError(Exception): pass

class MovementService:
    """L2: перевод физических параметров в PWM и безопасное движение."""
    def __init__(self, motor_service, ultrasonic, servo, movement_repository,
                 calibration_service, car_repository, session_factory):
        self.motor_service, self.ultrasonic, self.servo = motor_service, ultrasonic, servo
        self.repository, self.calibration, self.car_repository = movement_repository, calibration_service, car_repository
        self.session_factory = session_factory
        self._thread = None; self._stop_requested = threading.Event(); self._lock = threading.RLock()
        self._current_id = None; self._status = 'IDLE'; self._started = None
        # Езда вдоль стены: лог, подмена sleep/часов в тестах, лок «стоп vs ШИМ»
        self.log_dir = LOG_DIR; self.last_log_path = None
        self._sleep = time.sleep; self._clock = time.monotonic; self._pwm_lock = threading.Lock()

    def start(self, direction, angular_speed, distance_m=None, duration_s=None):
        with self._lock:
            if self.status() == 'MOVING': raise MovementBusyError('Машинка уже едет')
            if direction not in ('forward', 'backward'): raise ValueError('direction: forward или backward')
            if (distance_m is None) == (duration_s is None): raise ValueError('Укажите ровно одно: distance_m или duration_s')
            if angular_speed <= 0: raise ValueError('angular_speed должен быть больше нуля')
            if duration_s is not None and not 0 < duration_s <= config.MAX_DURATION_S: raise ValueError('Время должно быть от 0 до 30 секунд')
            car = self.car_repository.get()
            speed = angular_speed * (car.wheel_radius / 1000.0)
            if speed <= 0: raise ValueError('Расчётная скорость должна быть положительной')
            if distance_m is not None:
                if distance_m <= 0: raise ValueError('distance_m должен быть больше нуля')
                duration_s = distance_m / speed
                if duration_s > config.MAX_DURATION_S: raise ValueError('Длительность движения превышает 30 секунд')
            else:
                distance_m = speed * duration_s
            try:
                duty = self.calibration.duty_for(speed)
            except ValueError as exc:
                raise CalibrationUnavailableError(str(exc)) from exc
            duty = round(duty, 2)
            if not config.MIN_DUTY_PERCENT <= duty <= config.MAX_DUTY_PERCENT:
                raise CalibrationUnavailableError(f'Калибровка дала PWM {duty:.1f}%, вне рабочего диапазона')
            if direction == 'forward':
                self.servo.set_angle(config.SERVO_CENTER_ANGLE); time.sleep(config.SERVO_SETTLE_S); self.servo.detach()
                distance_cm = self.ultrasonic.distance_cm()
                if distance_cm <= distance_m * 100 + config.OBSTACLE_STOP_CM:
                    raise ObstacleTooCloseError(f'Недостаточно места: {distance_cm:.1f} см')
            movement = self.repository.create(Movement(car_id=car.id, direction=direction, speed=speed,
                target_distance=distance_m, target_duration=duration_s, status='RUNNING'))
            self._current_id = movement.id; self._status = 'MOVING'; self._started = time.monotonic(); self._stop_requested = threading.Event()
            try: self.motor_service.run_all(duty, duration_s, direction)
            except Exception:
                self.repository.finish(movement.id, 'FAILED', 'ERROR', 0); self._status='ERROR'; self._current_id=None; raise
            self._thread = threading.Thread(target=self._watch, args=(movement.id, direction, duration_s, self._stop_requested), daemon=True)
            self._thread.start()
            return movement

    def stop(self):
        # Под локом: поток не подаст ШИМ после этой точки
        with self._pwm_lock:
            self._stop_requested.set()
        # Не освобождаем состояние до завершения watcher: иначе новая команда
        # могла бы стартовать, пока старый watcher ещё выполняет finally.
        self.motor_service.stop()
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.0)

    def status(self):
        if self._status == 'MOVING' and (self._thread is None or not self._thread.is_alive()): return 'IDLE'
        return self._status

    def get(self, movement_id): return self.repository.get(movement_id)

    def _watch(self, movement_id, direction, duration_s, stop_event):
        started = time.monotonic(); status, reason = 'DONE', 'COMPLETED'
        try:
            while time.monotonic()-started < duration_s:
                if stop_event.is_set(): status, reason = 'STOPPED', 'USER'; break
                if direction == 'forward' and self.ultrasonic.distance_cm() < config.OBSTACLE_STOP_CM:
                    status, reason = 'STOPPED', 'OBSTACLE'; break
                stop_event.wait(config.DISTANCE_CHECK_INTERVAL_S)
        except Exception:
            status, reason = 'FAILED', 'ERROR'
        finally:
            self.motor_service.stop()
            elapsed = time.monotonic()-started
            with self._lock:
                if self._current_id == movement_id:
                    self.repository.finish(movement_id, status, reason, elapsed)
                    self._current_id=None; self._status = 'ERROR' if status == 'FAILED' else 'IDLE'

    # ---------- L2: езда вдоль стены (стена слева) ----------

    def start_follow_wall(self, duration_s):
        """Ехать вдоль стены duration_s секунд в отдельном потоке."""
        with self._lock:
            if self.status() == 'MOVING':
                raise MovementBusyError('Машинка уже едет')
            if self.motor_service.is_running():
                raise MotorBusyError('Моторы уже крутятся')
            if not 0 < duration_s <= config.MAX_DURATION_S:
                raise ValueError(f'duration_s должен быть больше 0 и не более {config.MAX_DURATION_S}')
            car = self.car_repository.get()
            self._turn_sensor_to_wall()
            path = self._new_wall_log_path()
            run_log = RunLogger(path)
            try:
                movement = self.repository.create(Movement(
                    car_id=car.id, direction='forward', speed=config.MODEL_V_CM_S / 100,
                    target_distance=None, target_duration=duration_s, status='RUNNING'))
            except Exception:
                run_log.close()
                raise
            self.last_log_path = path
            self._current_id = movement.id; self._status = 'MOVING'
            self._started = self._clock(); self._stop_requested = threading.Event()
            self._thread = threading.Thread(
                target=self._follow_wall,
                args=(movement.id, duration_s, self._stop_requested, run_log),
                daemon=True,
            )
            self._thread.start()
            return movement

    def _turn_sensor_to_wall(self):
        self.servo.set_angle(config.SERVO_WALL_ANGLE)
        self._sleep(config.SERVO_SETTLE_S)
        self.servo.detach()

    def _new_wall_log_path(self):
        # Миллисекунды в имени: два заезда в одну секунду не перезапишут друг друга
        now = datetime.now()
        return Path(self.log_dir) / f"wall_{now:%Y%m%d_%H%M%S}_{now.microsecond // 1000:03d}.csv"

    def _follow_wall(self, movement_id, duration_s, stop_event, run_log):
        started = self._clock()
        status, reason = 'DONE', 'COMPLETED'
        try:
            status, reason = self._wall_loop(started, duration_s, stop_event, run_log)
        except Exception:  # любая ошибка: стоп и FAILED, трейс в лог
            logger.exception('Ошибка в цикле езды вдоль стены')
            status, reason = 'FAILED', 'ERROR'
        finally:
            self._finish_wall_run(movement_id, status, reason, self._clock() - started, run_log)

    def _finish_wall_run(self, movement_id, status, reason, elapsed, run_log):
        """Каждый шаг отдельно: сбой одного не мешает остальным."""
        try:
            self.motor_service.stop()
        except Exception:
            logger.exception('Не удалось остановить моторы после езды вдоль стены')
        try:
            run_log.close()
        except Exception:
            logger.exception('Не удалось закрыть лог езды вдоль стены')
        try:
            self._finish_movement(movement_id, status, reason, elapsed)
        except Exception:
            logger.exception('Не удалось записать итог езды вдоль стены')

    def _wall_loop(self, started, duration_s, stop_event, run_log):
        """Цикл с шагом MODEL_T_S. Возвращает (status, stop_reason).

        d_prev — последний хороший замер, steps — шагов с него. Сбойный замер
        (скачок быстрее, чем машинка может ехать вбок, или дальше WALL_MAX_CM)
        в курс не идёт: рулим только по ошибке расстояния от d_prev.
        Через пропуск курс не считаем (psi = 0): какой из двух замеров верный,
        неизвестно; со следующего шага курс снова по соседним замерам.
        """
        k, d_prev, steps, bad = 0, None, 1, 0
        while True:
            step_started = self._clock()
            t_s = step_started - started
            if t_s >= duration_s:
                return 'DONE', 'COMPLETED'
            if stop_event.is_set():
                return 'STOPPED', 'USER'
            d = self.ultrasonic.distance_cm()
            # Слишком близко — стоп сразу; на первом замере сверять не с чем
            if d < config.WALL_MIN_CM or (d_prev is None and d > config.WALL_MAX_CM):
                logger.warning('Стена потеряна: %.1f см (допустимо %s..%s), стоп',
                               d, config.WALL_MIN_CM, config.WALL_MAX_CM)
                return 'STOPPED', 'WALL_LOST'
            ok = d_prev is None or (d <= config.WALL_MAX_CM and is_plausible(d, d_prev, steps))
            if ok:
                bad = 0
                e, psi, delta = self._wall_command(d, d_prev if steps == 1 else None)
            else:
                bad += 1
                if bad >= config.WALL_MAX_BAD_READINGS:
                    logger.warning('Сбойных замеров подряд: %s (последний %.1f см), стоп', bad, d)
                    return 'STOPPED', 'WALL_LOST'
                e, psi = d_prev - config.WALL_TARGET_CM, 0.0
                delta = control(e, psi)
            duties = self._apply_wall_duty(delta, stop_event)
            if duties is None:
                return 'STOPPED', 'USER'
            e_pred, _ = predict(e, psi, delta)
            change = 0.0 if d_prev is None else d - d_prev
            run_log.log(k, t_s, d, e, change, psi, delta, e_pred, *duties, sensor_ok=ok)
            k += 1
            if ok:
                d_prev, steps = d, 1
            else:
                steps += 1
            self._wait_step(step_started)

    def _wall_command(self, d, d_prev):
        """Ошибка, курс и команда поворота по замеру. Без d_prev курс 0."""
        e = d - config.WALL_TARGET_CM
        psi = 0.0 if d_prev is None else estimate_psi(d, d_prev)
        return e, psi, control(e, psi)

    def _apply_wall_duty(self, delta, stop_event):
        """Подать ШИМ сторон; None, если уже нажали стоп."""
        left, right = delta_to_duty(delta)
        with self._pwm_lock:
            if stop_event.is_set():
                return None
            left = self.motor_service.set_side_duty('left', left)
            right = self.motor_service.set_side_duty('right', right)
        return left, right

    def _wait_step(self, step_started):
        """Период считаем от начала шага."""
        remaining = config.MODEL_T_S - (self._clock() - step_started)
        if remaining > 0:
            self._sleep(remaining)

    def _finish_movement(self, movement_id, status, reason, elapsed):
        with self._lock:
            if self._current_id == movement_id:
                self.repository.finish(movement_id, status, reason, elapsed)
                self._current_id = None
                self._status = 'ERROR' if status == 'FAILED' else 'IDLE'
