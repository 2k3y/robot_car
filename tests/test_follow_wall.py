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
