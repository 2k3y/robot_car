SIDES = ("left", "right")


def side_motor_ids(motors_config, side):
    """id моторов одной стороны; неизвестная сторона или нет моторов -> ValueError."""
    if side not in SIDES:
        raise ValueError(f"Сторона только left или right, получено: {side!r}")
    ids = [motor_id for motor_id, pins in motors_config.items() if pins.get("side") == side]
    if not ids:
        raise ValueError(f"Нет моторов со стороной {side}")
    return ids


class GpioEngine:
    """L1: управление H-мостами моторов через gpiozero."""
    def __init__(self, motors_config):
        from gpiozero import DigitalOutputDevice, PWMOutputDevice
        self.motors_config = motors_config
        self.motors = {}
        try:
            for motor_id, pins in motors_config.items():
                self.motors[motor_id] = {
                    'forward': DigitalOutputDevice(pins['forward'], initial_value=False),
                    'backward': DigitalOutputDevice(pins['backward'], initial_value=False),
                    'pwm': PWMOutputDevice(pins['pwm'], frequency=100, initial_value=0),
                }
        except Exception:
            self.close()
            raise
        self.motor_ids = list(self.motors)

    def drive(self, motor_id, direction, duty):
        motor = self.motors[motor_id]
        motor['pwm'].value = 0
        motor['forward'].value = direction == 'forward'
        motor['backward'].value = direction == 'backward'
        motor['pwm'].value = max(0.0, min(1.0, float(duty)))

    def drive_all(self, direction, duty):
        for motor_id in self.motor_ids:
            self.drive(motor_id, direction, duty)

    # Крутит все моторы одной стороны, duty от 0.0 до 1.0
    def drive_side(self, side, direction, duty):
        for motor_id in side_motor_ids(self.motors_config, side):
            self.drive(motor_id, direction, duty)

    def stop(self, motor_id=None):
        ids = self.motor_ids if motor_id is None else [motor_id]
        for current_id in ids:
            motor = self.motors.get(current_id)
            if motor is None:
                continue
            motor['pwm'].off(); motor['forward'].off(); motor['backward'].off()

    def close(self):
        for motor in self.motors.values():
            for device in motor.values():
                try:
                    device.off(); device.close()
                except Exception:
                    pass
