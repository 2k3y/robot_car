class GpioUltrasonic:
    def __init__(self, trigger, echo):
        from gpiozero import DistanceSensor
        self.sensor = DistanceSensor(echo=echo, trigger=trigger,
                                     min_distance=0.02, max_distance=4)

    def distance_cm(self):
        return self.sensor.distance * 100

    def close(self):
        self.sensor.close()
