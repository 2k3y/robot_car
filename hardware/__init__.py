import config
from hardware.servo import GpioServo, FakeServo
from hardware.engine import GpioEngine, FakeEngine
from hardware.ultrasonic import GpioUltrasonic, FakeUltrasonic


def create_hardware(fake=False):
    if fake:
        engine = FakeEngine(config.MOTORS)
        ultrasonic = FakeUltrasonic(**config.ULTRASONIC)
        servo = FakeServo(**config.SERVO)
    else:
        engine = GpioEngine(config.MOTORS)
        ultrasonic = GpioUltrasonic(**config.ULTRASONIC)
        servo = GpioServo(**config.SERVO)
    return engine, ultrasonic, servo
