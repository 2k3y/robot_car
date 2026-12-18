class GpioUltrasonic:
    def __init__(self, trigger, echo):
        from gpiozero import DistanceSensor

        # gpiozero 2.0.1 DistanceSensor has no min_distance parameter
        self.sensor = DistanceSensor(echo=echo, trigger=trigger, max_distance=4)

    def distance_cm(self):
        return self.sensor.distance * 100

    def close(self):
        self.sensor.close()
