import csv
import threading
from typing import ClassVar

import pytest
from sqlalchemy.orm import sessionmaker

import config
import services.movement_service as movement_module
from hardware.fake import FakeEngine, FakeServo, FakeUltrasonic, SimWallUltrasonic
from models.car import Car
from repositories.calibration_repository import CalibrationRepository
from repositories.car_repository import CarRepository
from repositories.movement_repository import MovementRepository
from services.calibration_service import CalibrationService
from services.motor_service import MotorBusyError, MotorService
from services.movement_service import MovementBusyError, MovementService


class FakeClock:
    """Время идёт только через sleep. В потоке езды sleep может ждать «ворота»."""

    def __init__(self):
        self.now = 0.0
        self.gate = None  # threading.Event: поток ждёт его на каждом шаге

    def __call__(self):
        return self.now

    def sleep(self, dt):
        self.now += dt
        if (
            self.gate is not None
            and threading.current_thread() is not threading.main_thread()
        ):
            self.gate.wait(2)


class SpyLogger(movement_module.RunLogger):
    instances: ClassVar[list] = []

    def __init__(self, path):
        super().__init__(path)
        SpyLogger.instances.append(self)


@pytest.fixture
def session_factory(db_engine):
    factory = sessionmaker(bind=db_engine, autoflush=False, expire_on_commit=False)
    with factory() as session:
        session.add(Car(name="robot_car", wheel_radius=33.75))
        session.commit()
    return factory


@pytest.fixture
def engine():
    return FakeEngine(config.MOTORS)


@pytest.fixture
def make_movement(session_factory, engine, tmp_path, monkeypatch):
    SpyLogger.instances = []
    monkeypatch.setattr(movement_module, "RunLogger", SpyLogger)

    def build(ultrasonic):
        service = MovementService(
            MotorService(engine, engine.motor_ids),
            ultrasonic,
            FakeServo(),
            MovementRepository(session_factory),
            CalibrationService(CalibrationRepository(session_factory)),
            CarRepository(session_factory),
            session_factory,
        )
        clock = FakeClock()
        service._clock, service._sleep = clock, clock.sleep
        service.log_dir = tmp_path / "logs"
        return service, clock

    return build


def run_to_end(service, duration_s):
    movement = service.start_follow_wall(duration_s)
    service._thread.join(timeout=10)
    assert not service._thread.is_alive()
    return service.get(movement.id)


def read_rows(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_converges_to_target(make_movement, engine):
    service, _ = make_movement(SimWallUltrasonic(engine, e0=8.0, noise_cm=0.3, seed=1))
    result = run_to_end(service, 10)
    rows = read_rows(service.last_log_path)
    assert result.status == "DONE"
    assert len(rows) == pytest.approx(100, abs=1)
    tail = [float(r["error_cm"]) for r in rows[-20:]]
    assert max(abs(e) for e in tail) < 1.5
    # без раскачки: не уходим заметно за цель
    assert min(float(r["distance_cm"]) for r in rows) > config.WALL_TARGET_CM - 1.5
    assert service.servo.angle == config.SERVO_WALL_ANGLE and service.servo.detached
    assert engine.calls[-1] == ("stop", None)
    assert SpyLogger.instances[0].file.closed


@pytest.mark.parametrize("distance", [config.WALL_MAX_CM + 1, config.WALL_MIN_CM - 1])
def test_stops_when_wall_lost(make_movement, engine, distance):
    service, _ = make_movement(FakeUltrasonic(distance=distance))
    result = run_to_end(service, 5)
    assert (result.status, result.stop_reason) == ("STOPPED", "WALL_LOST")
    assert not any(call[0] == "drive" for call in engine.calls)
    assert engine.calls[-1] == ("stop", None)
    assert SpyLogger.instances[0].file.closed
    assert read_rows(service.last_log_path) == []


def test_busy_and_user_stop(make_movement, engine):
    service, clock = make_movement(FakeUltrasonic(distance=25))
    clock.gate = threading.Event()
    movement = service.start_follow_wall(5)
    assert service.status() == "MOVING"
    with pytest.raises(MovementBusyError):
        service.start_follow_wall(5)
    service.stop()
    clock.gate.set()
    service._thread.join(timeout=5)
    result = service.get(movement.id)
    assert (result.status, result.stop_reason) == ("STOPPED", "USER")
    assert service.status() == "IDLE"
    assert engine.calls[-1] == ("stop", None)
    assert SpyLogger.instances[0].file.closed


@pytest.mark.parametrize("duration", [0, -1, config.MAX_DURATION_S + 1])
def test_bad_duration(make_movement, duration):
    service, _ = make_movement(FakeUltrasonic(distance=25))
    with pytest.raises(ValueError):
        service.start_follow_wall(duration)


def test_motor_busy_when_motors_running(make_movement):
    service, _ = make_movement(FakeUltrasonic(distance=25))
    service.motor_service.run_all(50, 5)
    try:
        with pytest.raises(MotorBusyError):
            service.start_follow_wall(5)
    finally:
        service.motor_service.stop()


class SeqUltrasonic:
    """Отдаёт замеры по списку, потом повторяет последний."""

    def __init__(self, values):
        self.values = list(values)
        self.i = 0

    def distance_cm(self):
        value = self.values[min(self.i, len(self.values) - 1)]
        self.i += 1
        return value


def test_single_jump_is_ignored(make_movement, engine):
    # Скачок 24 -> 59.5 -> 22.8 из реального лога wall_20261218_193640
    service, _ = make_movement(SeqUltrasonic([25, 25, 24, 59.5, 59.5, 22.8, 23, 23]))
    result = run_to_end(service, 1)
    rows = read_rows(service.last_log_path)
    assert result.status == "DONE"
    assert "".join(r["sensor_ok"] for r in rows[:8]) == "11100111"
    for r in rows[3:5]:
        assert float(r["psi"]) == 0.0
        # руль только по ошибке расстояния от последнего хорошего замера (24 см)
        assert float(r["delta"]) == pytest.approx(
            -config.WALL_K1 * (24 - config.WALL_TARGET_CM)
        )
    # первый хороший замер после сбоя: курс не считаем, потом снова по соседним
    assert float(rows[5]["psi"]) == 0.0
    assert float(rows[6]["psi"]) == pytest.approx(
        movement_module.estimate_psi(23, 22.8), abs=1e-4
    )
    for r in rows:
        assert config.MIN_DUTY_PERCENT < float(r["left_duty"]) < config.MAX_DUTY_PERCENT
        assert (
            config.MIN_DUTY_PERCENT < float(r["right_duty"]) < config.MAX_DUTY_PERCENT
        )


def test_reading_after_gap_gives_zero_psi(make_movement, engine):
    # Ложное 45 держится: через 4 шага сдвиг 20 см уже допустим, но угол не 90°
    service, _ = make_movement(SeqUltrasonic([25, 25, 45]))
    run_to_end(service, 1)
    rows = read_rows(service.last_log_path)
    assert "".join(r["sensor_ok"] for r in rows[:6]) == "110001"
    assert float(rows[5]["psi"]) == 0.0
    assert max(abs(float(r["psi"])) for r in rows) < 0.01


@pytest.mark.parametrize("far", [60.0, config.WALL_MAX_CM + 5])
def test_stops_after_bad_readings_in_a_row(make_movement, engine, far):
    service, _ = make_movement(SeqUltrasonic([25, 25, far]))
    result = run_to_end(service, 5)
    rows = read_rows(service.last_log_path)
    assert (result.status, result.stop_reason) == ("STOPPED", "WALL_LOST")
    # 2 хороших шага + (WALL_MAX_BAD_READINGS - 1) сбойных, на следующем — стоп
    assert len(rows) == 2 + config.WALL_MAX_BAD_READINGS - 1
    assert all(r["sensor_ok"] == "0" for r in rows[2:])
    assert engine.calls[-1] == ("stop", None)


def test_too_close_stops_at_once(make_movement, engine):
    service, _ = make_movement(SeqUltrasonic([25, 25, config.WALL_MIN_CM - 1]))
    result = run_to_end(service, 5)
    assert (result.status, result.stop_reason) == ("STOPPED", "WALL_LOST")
    assert len(read_rows(service.last_log_path)) == 2


class BrokenUltrasonic:
    def distance_cm(self):
        raise OSError("датчик отвалился")


def test_sensor_error_fails_movement(make_movement, engine):
    service, _ = make_movement(BrokenUltrasonic())
    result = run_to_end(service, 5)
    assert (result.status, result.stop_reason) == ("FAILED", "ERROR")
    assert service.status() == "ERROR"
    assert engine.calls[-1] == ("stop", None)
    assert SpyLogger.instances[0].file.closed
