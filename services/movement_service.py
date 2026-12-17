import threading, time
import config
from models.movement import Movement
from models.car import Car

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
        # Не освобождаем состояние до завершения watcher: иначе новая команда
        # могла бы стартовать, пока старый watcher ещё выполняет finally.
        self._stop_requested.set()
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
