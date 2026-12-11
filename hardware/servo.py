class GpioServo:
    """Серво, на котором стоит датчик. 90° смотрит прямо."""

    def __init__(self, pin):
        from gpiozero import AngularServo

        self.servo = AngularServo(
            pin,
            min_angle=0,
            max_angle=180,
            min_pulse_width=0.0005,  # 0,5 мс, из тех доки
            max_pulse_width=0.0025,  # 2,5 мс
        )
        self.angle = None

    def set_angle(self, angle):
        self.servo.angle = angle
        self.angle = angle

    def detach(self):
        self.servo.detach() # здесь мы перестаем подавать сигналы чтобы не дергался


class FakeServo:

    def __init__(self, pin=None):

        self.pin = pin
        self.angle = None

    def set_angle(self, angle):
        self.angle = angle
        print(f"[серво] {angle}°")

    def detach(self):
        print("[серво] отпущен")