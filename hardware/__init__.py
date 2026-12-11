from hardware.servo import GpioServo, FakeServo
from hardware.engine import GpioEngine, FakeEngine
from hardware.ultrasonic import GpioUltrasonic, FakeUltrasonic


def create_hardware(fake=False, component_service=None):
    """
    Создаёт объекты оборудования, получая параметры из БД.
    """

    if component_service is None:
        raise ValueError(
            "Не передан ComponentService"
        )

    # Получаем конфигурации через сервис и репозиторий.
    motors_config, ultrasonic_config, servo_config = (
        component_service.get_hardware_configs()
    )

    if fake:

        engine = FakeEngine(motors_config)

        ultrasonic = FakeUltrasonic(
            **ultrasonic_config
        )

        servo = FakeServo(
            **servo_config
        )

    else:

        engine = GpioEngine(motors_config)

        ultrasonic = GpioUltrasonic(
            **ultrasonic_config
        )

        servo = GpioServo(
            **servo_config
        )

    return engine, ultrasonic, servo