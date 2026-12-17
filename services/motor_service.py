import threading
import config


class MotorBusyError(Exception):
    """Мотор или группа моторов уже запущены."""


class MotorService:
    """L1: управление отдельными моторами и группами моторов."""
    def __init__(self, engine, motor_ids):
        self.engine = engine
        self.motor_ids = tuple(motor_ids)
        if not self.motor_ids:
            raise ValueError('В БД не найдены моторы')
        self.timers = {}
        self._lock = threading.RLock()

    def _validate(self, duty_percent, duration_s, direction):
        if not config.MIN_DUTY_PERCENT <= duty_percent <= config.MAX_DUTY_PERCENT:
            raise ValueError('duty_percent должен быть от 30 до 100')
        if not 0 < duration_s <= config.MAX_DURATION_S:
            raise ValueError(f'duration_s должен быть больше 0 и не более {config.MAX_DURATION_S}')
        if direction not in ('forward', 'backward'):
            raise ValueError('direction: forward или backward')

    def run(self, motor_id, duty_percent, duration_s, direction='forward'):
        self.run_many({motor_id: {'duty_percent': duty_percent,
                                  'duration_s': duration_s, 'direction': direction}})

    def run_many(self, settings):
        """Запустить указанные моторы почти одновременно; при ошибке откатить запуск."""
        if not settings:
            raise ValueError('Не заданы моторы для запуска')
        for motor_id, params in settings.items():
            if motor_id not in self.motor_ids:
                raise KeyError(f'Нет мотора {motor_id}')
            self._validate(params['duty_percent'], params['duration_s'], params['direction'])
        with self._lock:
            busy = set(settings).intersection(self.timers)
            if busy:
                raise MotorBusyError(f'Моторы уже крутятся: {sorted(busy)}')
            started = []
            timers = {}
            try:
                # Сначала выставляем все направления и PWM, затем запускаем таймеры.
                for motor_id, params in settings.items():
                    self.engine.drive(motor_id, params['direction'], params['duty_percent'] / 100)
                    started.append(motor_id)
                for motor_id, params in settings.items():
                    timer = threading.Timer(params['duration_s'], self._finish, args=[motor_id])
                    timer.daemon = True
                    timers[motor_id] = timer
                self.timers.update(timers)
                for timer in timers.values():
                    timer.start()
            except Exception:
                for timer in timers.values():
                    timer.cancel()
                for motor_id in started:
                    try:
                        self.engine.stop(motor_id)
                    except Exception:
                        pass
                    self.timers.pop(motor_id, None)
                raise

    def run_all(self, duty_percent, duration_s, direction='forward'):
        self._validate(duty_percent, duration_s, direction)
        self.run_many({motor_id: {'duty_percent': duty_percent,
                                  'duration_s': duration_s, 'direction': direction}
                       for motor_id in self.motor_ids})

    def stop(self):
        with self._lock:
            for timer in list(self.timers.values()):
                timer.cancel()
            self.timers.clear()
            self.engine.stop()

    def is_running(self, motor_id=None):
        with self._lock:
            return bool(self.timers) if motor_id is None else motor_id in self.timers

    def is_running_by_id(self, motor_id):
        return self.is_running(motor_id)

    # Безопасный ШИМ одной стороны (без таймера): кламп в MIN..MAX_DUTY_PERCENT
    def set_side_duty(self, side, duty_percent, direction='forward'):
        if side not in ('left', 'right'):
            raise ValueError('Сторона только left или right')
        if direction not in ('forward', 'backward'):
            raise ValueError('Направление только forward или backward')
        duty_percent = max(config.MIN_DUTY_PERCENT, min(duty_percent, config.MAX_DUTY_PERCENT))
        self.engine.drive_side(side, direction, duty_percent / 100)
        return duty_percent

    def _finish(self, motor_id):
        with self._lock:
            try:
                self.engine.stop(motor_id)
            finally:
                self.timers.pop(motor_id, None)
