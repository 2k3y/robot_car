class GpioServo:
    """Серво, на котором установлен датчик; 90° — прямо."""
    def __init__(self, pin):
        from gpiozero import AngularServo
        self.servo = AngularServo(pin, min_angle=0, max_angle=180,
                                  min_pulse_width=0.0005, max_pulse_width=0.0025)
        self.angle = None

    def set_angle(self, angle):
        self.servo.angle = angle
        self.angle = angle

    def detach(self):
        self.servo.detach()

    def close(self):
        self.servo.close()
