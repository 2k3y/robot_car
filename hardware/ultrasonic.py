import config


class GpioUltrasonic:
    def __init__(self, trigger, echo, queue_len=None):
        from gpiozero import DistanceSensor

        # Медиана из queue_len замеров (по ~0.06 с): меньше — меньше задержка.
        # Выбросы отбрасывает езда вдоль стены (control.model.is_plausible).
        queue_len = config.ULTRASONIC_QUEUE_LEN if queue_len is None else queue_len
        if not isinstance(queue_len, int) or queue_len < 1:
            raise ValueError(
                f"ULTRASONIC_QUEUE_LEN должен быть целым >= 1, получено {queue_len!r}"
            )
        # gpiozero 2.0.1 DistanceSensor has no min_distance parameter
        self.sensor = DistanceSensor(
            echo=echo, trigger=trigger, max_distance=4, queue_len=queue_len
        )

    def distance_cm(self):
        return self.sensor.distance * 100

    def close(self):
        self.sensor.close()
