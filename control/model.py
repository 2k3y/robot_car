"""Модель езды вдоль стены (L3). Чистые функции, без железа и сети.

Стена слева, датчик смотрит влево.
e = d - WALL_TARGET_CM: e > 0 — машинка дальше от стены, чем нужно.
psi — курс относительно стены, рад: psi > 0 — едем от стены.
delta — команда поворота: delta > 0 — поворот вправо (от стены), psi растёт.
"""

import math

import config

# Сколько машинка проезжает за один шаг цикла, см
STEP_CM = config.MODEL_V_CM_S * config.MODEL_T_S

# Масштаб delta -> ШИМ: delta = 0.01 даёт +1 % слева и -1 % справа
DUTY_PER_DELTA = 100.0


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(value, high))


def estimate_psi(d: float, d_prev: float) -> float:
    """Курс по двум соседним замерам расстояния, рад."""
    return math.asin(_clamp((d - d_prev) / STEP_CM, -1.0, 1.0))


def is_plausible(d: float, d_prev: float, steps: int = 1) -> bool:
    """Мог ли замер получиться физически: за шаг вбок не больше STEP_CM (курс 90°).

    Больший скачок — сбой датчика (эхо потеряно или отражение не от стены).
    """
    return abs(d - d_prev) <= STEP_CM * steps


def predict(e: float, psi: float, delta: float) -> tuple[float, float]:
    """Прогноз (e, psi) на следующий шаг при команде delta."""
    e_next = e + STEP_CM * math.sin(psi)
    psi_next = psi + config.MODEL_K * delta * config.MODEL_T_S
    return e_next, psi_next


if not 0 < config.WALL_MAX_PSI <= math.pi / 2:
    raise ValueError(
        f"WALL_MAX_PSI={config.WALL_MAX_PSI} должен быть больше 0 и не более pi/2"
    )


def control(e: float, psi: float) -> float:
    """Регулятор: далеко (e > 0) или курс от стены (psi > 0) -> delta < 0, к стене.

    Курс берём не больше WALL_MAX_PSI по модулю: рельеф стены и рывки датчика
    дают ложные большие углы, а при настоящем большом угле датчик теряет стену.
    """
    psi = _clamp(psi, -config.WALL_MAX_PSI, config.WALL_MAX_PSI)
    return -(config.WALL_K1 * e + config.WALL_K2 * psi)


def _clamp_duty(duty: float) -> float:
    return _clamp(duty, config.MIN_DUTY_PERCENT, config.MAX_DUTY_PERCENT)


def delta_to_duty(delta: float) -> tuple[float, float]:
    """delta -> (левый, правый) ШИМ в %, с клампом MIN..MAX_DUTY_PERCENT."""
    left = config.WALL_BASE_LEFT + DUTY_PER_DELTA * delta
    right = config.WALL_BASE_RIGHT - DUTY_PER_DELTA * delta
    return _clamp_duty(left), _clamp_duty(right)


def duty_to_delta(left: float, right: float) -> float:
    """Обратная к delta_to_duty (вне клампа), нужна для симуляции."""
    diff = (left - config.WALL_BASE_LEFT) - (right - config.WALL_BASE_RIGHT)
    return diff / (2 * DUTY_PER_DELTA)
