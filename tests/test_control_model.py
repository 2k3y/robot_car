import pytest

import config
from control import model


def test_flat_wall_gives_zero_psi():
    assert model.estimate_psi(30.0, 30.0) == 0.0


def test_psi_sign_and_clamp():
    assert model.estimate_psi(31.0, 30.0) > 0  # отъезжаем от стены
    assert model.estimate_psi(1000.0, 0.0) == pytest.approx(1.5707963, abs=1e-6)


def test_is_plausible():
    step = model.STEP_CM
    assert model.is_plausible(25.0 + step, 25.0)
    assert model.is_plausible(25.0 - step, 25.0)
    assert not model.is_plausible(25.0 + step + 0.1, 25.0)
    assert not model.is_plausible(59.5, 24.0)  # скачок из реального лога
    # после пропущенных шагов допустим больший сдвиг
    assert model.is_plausible(25.0 + 2 * step, 25.0, steps=2)


def test_predict_keeps_e_when_parallel():
    e_next, psi_next = model.predict(5.0, 0.0, 0.0)
    assert e_next == 5.0
    assert psi_next == 0.0


def test_predict_turn_changes_psi():
    _, psi_next = model.predict(0.0, 0.0, 0.1)
    assert psi_next == pytest.approx(config.MODEL_K * 0.1 * config.MODEL_T_S)


def test_control_sign():
    assert model.control(8.0, 0.0) < 0  # далеко -> к стене
    assert model.control(-8.0, 0.0) > 0  # близко -> от стены
    assert model.control(0.0, 0.2) < 0  # курс от стены -> доворот к стене
    assert model.control(0.0, 0.0) == 0


def test_control_limits_psi():
    limit = config.WALL_MAX_PSI
    # скачок 24.3 -> 28.4 из лога wall_run27 дал psi 0.98: учитываем только предел
    assert model.control(3.4, 0.98) == pytest.approx(model.control(3.4, limit))
    assert model.control(0.0, -1.4) == pytest.approx(model.control(0.0, -limit))
    # малые углы не меняются
    assert model.control(0.0, 0.1) == pytest.approx(-config.WALL_K2 * 0.1)


def test_delta_to_duty_symmetric():
    left, right = model.delta_to_duty(0.05)
    assert left - config.WALL_BASE_LEFT == pytest.approx(config.WALL_BASE_RIGHT - right)
    assert model.delta_to_duty(0.0) == (config.WALL_BASE_LEFT, config.WALL_BASE_RIGHT)


def test_delta_to_duty_clamped():
    left, right = model.delta_to_duty(10.0)
    assert left == config.MAX_DUTY_PERCENT
    assert right == config.MIN_DUTY_PERCENT


@pytest.mark.parametrize("delta", [-0.1, -0.02, 0.0, 0.03, 0.15])
def test_duty_to_delta_inverse(delta):
    assert model.duty_to_delta(*model.delta_to_duty(delta)) == pytest.approx(delta)
