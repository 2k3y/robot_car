MOTORS = {
    1: {"name": "M1, левый", "forward": 23, "backward": 22, "pwm": 1},
    2: {"name": "M2, левый", "forward": 21, "backward": 20, "pwm": 0},
    3: {"name": "M3, правый", "forward": 25, "backward": 24, "pwm": 12},
    4: {"name": "M4, правый", "forward": 27, "backward": 26, "pwm": 13},
}

ULTRASONIC = {"trigger": 14, "echo": 4}
SERVO = {"pin": 5}

MIN_DUTY_PERCENT = 30
MAX_DUTY_PERCENT = 100
MAX_DURATION_S = 30