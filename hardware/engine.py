class GpioEngine:
    """Настоящие моторы через gpiozero."""

    def __init__(self, motors_config):
        self.motors_config = motors_config
        from gpiozero import Motor  # импорт тут, чтобы FakeEngine работал без gpiozero

        self.motors = {}
        for motor_id, pins in motors_config.items():
            self.motors[motor_id] = Motor(
                forward=pins["forward"],
                backward=pins["backward"],
                enable=pins["pwm"]  # на этот пин идёт ШИМ
            )
        self.motor_ids = list(self.motors.keys())

    def drive(self, motor_id, direction, duty):
        """duty от 0.0 до 1.0"""
        motor = self.motors[motor_id]
        if direction == "forward":
            motor.forward(duty)
        else:
            motor.backward(duty)

    def drive_all(self, direction, duty):
        motors = self.motors.values()
        for motor in motors:
            if direction == "forward":
                motor.forward(duty)
            else:
                motor.backward(duty)

    def stop(self, motor_id=None):
        """Без motor_id останавливает все моторы."""
        if motor_id is None:
            for motor in self.motors.values():
                motor.stop()
        else:
            self.motors[motor_id].stop()

    #Метод для кручения моторов одной стороны
    def drive_side(self, side, direction, duty):
        found = False
        for motor_id, pins in self.motors_config.items():
            if pins["side"] != side:
                continue
            self.drive(motor_id, direction, duty)
            found = True

        if not found:
            raise ValueError(f"Нет моторов со стороной {side}")





class FakeEngine:

    def __init__(self, motors_config):
        self.motors_config = motors_config
        self.motor_ids = list(motors_config)

    def drive(self, motor_id, direction, duty):
        print(
            f"[мотор {motor_id}] {direction}, ШИМ {duty:.2f}"
        )

    def drive_all(self, direction, duty):
        for motor_id in self.motor_ids:
            self.drive(motor_id, direction, duty)

    def stop(self, motor_id=None):
        if motor_id is None:
            print("[моторы] все стоп")
        else:
            print(f"[мотор {motor_id}] стоп")

    def drive_side(self, side, direction, duty):
        found = False
        for motor_id, pins in self.motors_config.items():
            if pins["side"] != side:
                continue
            self.drive(motor_id, direction, duty)
            found = True

        if not found:
            raise ValueError(f"Нет моторов со стороной {side}")