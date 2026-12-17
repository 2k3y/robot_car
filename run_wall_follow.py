"""Езда вдоль стены (стена слева) из командной строки.

python run_wall_follow.py --sim --duration 10   # симуляция без железа
python run_wall_follow.py --duration 10         # настоящее железо (Raspberry Pi), БД fastapi

Внимание: без --sim не запускать, пока работает сервис API (uvicorn) —
оба процесса возьмут одни и те же GPIO. Сначала остановите API.
"""

import argparse
import logging
import sys
from pathlib import Path

import config

PROJECT_ROOT = Path(__file__).resolve().parent


def build_sim():
    """Фейковое железо + SimWallUltrasonic (e=+8 см) + БД в памяти."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    import models  # noqa: F401  регистрирует таблицы
    from db.base import Base
    from hardware.fake import FakeEngine, FakeServo, SimWallUltrasonic
    from models.car import Car

    db = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=db)
    session_factory = sessionmaker(bind=db, autoflush=False, expire_on_commit=False)
    with session_factory() as session:
        session.add(Car(name="robot_car", wheel_radius=33.75))
        session.commit()
    engine = FakeEngine(config.MOTORS)
    ultrasonic = SimWallUltrasonic(engine, e0=8.0)
    return engine, ultrasonic, FakeServo(), session_factory


def build_real():
    """Настоящее железо, как в API: конфиг моторов из БД fastapi."""
    sys.path.insert(0, str(PROJECT_ROOT / "fastapi"))
    from app.database import SessionLocal  # type: ignore[import-not-found]

    from hardware import create_hardware
    from hardware.cached_ultrasonic import CachedUltrasonic
    from repositories.component_repository import ComponentRepository
    from services.component_service import ComponentService

    with SessionLocal() as session:
        components = ComponentService(ComponentRepository(session))
        engine, raw_ultrasonic, servo = create_hardware(components)
        sensor = next(c for c in components.list() if c.type == "sensor")
    ultrasonic = CachedUltrasonic(raw_ultrasonic, sensor.min_interval_ms or 60)
    return engine, ultrasonic, servo, SessionLocal


def build_movement(engine, ultrasonic, servo, session_factory):
    from repositories.calibration_repository import CalibrationRepository
    from repositories.car_repository import CarRepository
    from repositories.movement_repository import MovementRepository
    from services.calibration_service import CalibrationService
    from services.motor_service import MotorService
    from services.movement_service import MovementService

    motor = MotorService(engine, engine.motor_ids)
    return MovementService(
        motor,
        ultrasonic,
        servo,
        MovementRepository(session_factory),
        CalibrationService(CalibrationRepository(session_factory)),
        CarRepository(session_factory),
        session_factory,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Езда вдоль стены (стена слева)")
    parser.add_argument("--sim", action="store_true", help="симуляция без железа")
    parser.add_argument("--duration", type=float, default=10.0, help="сколько ехать, с")
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO, format="%(levelname)s %(name)s: %(message)s"
    )

    engine, ultrasonic, servo, session_factory = (
        build_sim() if args.sim else build_real()
    )
    movement = build_movement(engine, ultrasonic, servo, session_factory)
    try:
        movement.start_follow_wall(args.duration)
        movement._thread.join()
    except KeyboardInterrupt:
        movement.stop()
    finally:
        engine.stop()
        # CachedUltrasonic держит настоящий датчик в .sensor
        raw_sensor = getattr(ultrasonic, "sensor", None)
        for device in (engine, servo, raw_sensor):
            close = getattr(device, "close", None)
            if close is not None:
                close()
    print(f"CSV: {movement.last_log_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
