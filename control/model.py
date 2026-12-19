"""Математика езды вдоль стены. Только формулы: без железа, сети и времени.

Стена слева, датчик смотрит влево.
  d     — замер датчика, см
  e     — ошибка: d - WALL_TARGET_CM. e > 0 — машинка дальше от стены, чем нужно
  psi   — курс относительно стены, рад. psi > 0 — едем от стены
  delta — команда поворота. delta > 0 — поворот вправо (от стены)
"""

import math

import config

# Сколько машинка проезжает за один шаг цикла, см
STEP_CM = config.MODEL_V_CM_S * config.MODEL_T_S

# Масштаб delta -> ШИМ: delta = 0.01 даёт +1 % слева и -1 % справа
DUTY_PER_DELTA = 100.0

# Проверка конфига при запуске: иначе регулятор посчитает ерунду
if not 0 < config.WALL_MAX_PSI <= math.pi / 2:
    raise ValueError(
        f"WALL_MAX_PSI={config.WALL_MAX_PSI} должен быть больше 0 и не более pi/2"
    )


def limit(value: float, low: float, high: float) -> float:
    """Ограничить value снизу low и сверху high."""
    if value < low:
        return low
    if value > high:
        return high
    return value


def estimate_psi(d: float, d_prev: float) -> float:
    """Курс по двум соседним замерам, рад.

    За шаг машинка проезжает STEP_CM. Если за это время расстояние до стены
    изменилось на (d - d_prev), то sin(psi) = (d - d_prev) / STEP_CM.
    """
    sin_psi = limit((d - d_prev) / STEP_CM, -1.0, 1.0)
    return math.asin(sin_psi)


def control(e: float, psi: float) -> float:
    """Регулятор: команда поворота delta.

    Далеко от стены (e > 0) или едем от стены (psi > 0) -> delta < 0, поворот к стене.
    Курс учитываем не больше WALL_MAX_PSI: выступы стены и рывки датчика
    дают ложные большие углы, а при настоящем большом угле датчик всё равно теряет стену.
    """
    psi = limit(psi, -config.WALL_MAX_PSI, config.WALL_MAX_PSI)
    return -(config.WALL_K1 * e + config.WALL_K2 * psi)


def delta_to_duty(delta: float) -> tuple[float, float]:
    """Команда поворота -> ШИМ (левый, правый) в %, в пределах MIN..MAX_DUTY_PERCENT."""
    left = config.WALL_BASE_LEFT + DUTY_PER_DELTA * delta
    right = config.WALL_BASE_RIGHT - DUTY_PER_DELTA * delta
    left = limit(left, config.MIN_DUTY_PERCENT, config.MAX_DUTY_PERCENT)
    right = limit(right, config.MIN_DUTY_PERCENT, config.MAX_DUTY_PERCENT)
    return left, right


def duty_to_delta(left: float, right: float) -> float:
    """Обратно: ШИМ сторон -> delta (без учёта пределов). Нужна для симуляции."""
    diff = (left - config.WALL_BASE_LEFT) - (right - config.WALL_BASE_RIGHT)
    return diff / (2 * DUTY_PER_DELTA)


def predict(e: float, psi: float, delta: float) -> tuple[float, float]:
    """Прогноз (e, psi) на следующий шаг при команде delta. Пишется в лог как e_pred."""
    e_next = e + STEP_CM * math.sin(psi)
    psi_next = psi + config.MODEL_K * delta * config.MODEL_T_S
    return e_next, psi_next
