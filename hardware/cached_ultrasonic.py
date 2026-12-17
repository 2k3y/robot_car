import threading
import time


class CachedUltrasonic:
    """Единственный владелец физического датчика; сериализует опрос и кэширует эхо."""
    def __init__(self, sensor, min_interval_ms=60):
        self.sensor = sensor
        self.interval = max(0, min_interval_ms) / 1000
        self._lock = threading.Lock()
        self._last_at = 0.0
        self._last_value = None

    def distance_cm(self):
        with self._lock:
            now = time.monotonic()
            if self._last_value is None or now - self._last_at >= self.interval:
                self._last_value = self.sensor.distance_cm()
                self._last_at = time.monotonic()
            return self._last_value
