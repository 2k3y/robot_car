class GpioUltrasonic:
    def __init__(self, trigger, echo):
        from gpiozero import DistanceSensor

        # max_distance=4
        self.sensor = DistanceSensor(echo=echo, trigger=trigger, max_distance=4)

    def distance_cm(self):
        return self.sensor.distance * 100 # тут учесть что надо см на L2


class FakeUltrasonic:

    def __init__(self, trigger=None, echo=None, distance=100):

        self.trigger = trigger
        self.echo = echo
        self.distance = distance

    def distance_cm(self):
        return self.distance