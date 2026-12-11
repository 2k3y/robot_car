MOTORS = {
    1: {"name": "M1, левое заднее", "side": "left", "forward": 22, "backward": 23, "pwm": 1},
    2: {"name": "M2, левое переднее", "side": "left", "forward": 21, "backward": 20, "pwm": 0},
    3: {"name": "M3, правое переднее", "side": "right", "forward": 24, "backward": 25, "pwm": 12},
    4: {"name": "M4, правое заднее", "side": "right", "forward": 27, "backward": 26, "pwm": 13},
}

# ультразвуковой датчик
ULTRASONIC = {"trigger": 14, "echo": 4}

# серво, на котором стоит датчик
SERVO = {"pin": 5}

# моторы
MIN_DUTY_PERCENT = 30 # ниже этого значения мотор может не проснуться
MAX_DUTY_PERCENT = 100 # максимальный шим
MAX_DURATION_S = 30 # движение не дольше 30сек

# серво
SERVO_CENTER_ANGLE = 90        # датчик смотрит прямо, градусы
SERVO_MIN_ANGLE = 10           # дальше серво упирается, градусы
SERVO_MAX_ANGLE = 170          # дальше серво упирается, градусы

SERVO_MIN_PULSE_S = 0.0005     # импульс для 0°, секунды (0,5 мс)
SERVO_MAX_PULSE_S = 0.0025     # импульс для 180°, секунды (2,5 мс)

SERVO_SETTLE_S = 0.6           # сколько ждать, пока серво доедет, перед detach(), с

# ультразвук
ULTRASONIC_MIN_CM = 2          # ближе датчик не меряет, см
ULTRASONIC_MAX_CM = 400        # дальше датчик не меряет, см
ULTRASONIC_READ_INTERVAL_S = 0.06  # пауза между замерами, чтобы эхо не путалось, с

# безопасность езды
OBSTACLE_STOP_CM = 20          # ближе — остановка, см
DISTANCE_CHECK_INTERVAL_S = 0.1  # как часто проверять расстояние во время езды, с

# углы серво, при которых можно ехать вперед (если ультразвук смотрит в бок, то препятствия спереди не увидит)
FRONT_MIN_ANGLE = 70
FRONT_MAX_ANGLE = 110

