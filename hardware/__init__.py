"""Реальное GPIO-оборудование. Эмуляторы намеренно не поддерживаются."""
from hardware.servo import GpioServo
from hardware.engine import GpioEngine
from hardware.ultrasonic import GpioUltrasonic


def create_hardware(component_service):
    if component_service is None:
        raise ValueError('Не передан ComponentService')
    motors_config, ultrasonic_config, servo_config = component_service.get_hardware_configs()
    engine = ultrasonic = servo = None
    try:
        engine = GpioEngine(motors_config)
        ultrasonic = GpioUltrasonic(**ultrasonic_config)
        servo = GpioServo(**servo_config)
        return engine, ultrasonic, servo
    except Exception:
        for obj in (engine, ultrasonic, servo):
            if obj is not None:
                try:
                    obj.close() if hasattr(obj, 'close') else getattr(obj, 'sensor', None).close()
                except Exception:
                    pass
        raise
