import os, sys
from types import SimpleNamespace
from contextlib import asynccontextmanager
from pathlib import Path

# Existing L1/domain packages live in the project root next to fastapi/.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from app.database import Base, engine, SessionLocal
from app.routers import movements, hardware, calibration, components
from app.docs import TAGS
from models import Car, Component, Movement, CalibrationPoint
from repositories.component_repository import ComponentRepository
from repositories.movement_repository import MovementRepository
from repositories.calibration_repository import CalibrationRepository
from repositories.car_repository import CarRepository
from services.component_service import ComponentService
from services.motor_service import MotorService
from services.calibration_service import CalibrationService
from services.movement_service import MovementService
from hardware import create_hardware
from app.services.motor_settings_store import MotorSettingsStore

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    MovementRepository(SessionLocal).fail_running()
    settings_store = MotorSettingsStore(Path(__file__).resolve().parents[1] / 'data' / 'motor_settings.json')
    runtime = SimpleNamespace(engine=None, ultrasonic=None, servo=None, motor=None,
                              movement=None, hardware_error=None, settings_store=settings_store)
    try:
        with SessionLocal() as session:
            components_service = ComponentService(ComponentRepository(session))
            engine_hw, raw_ultrasonic, servo = create_hardware(components_service)
            runtime.engine, runtime.servo = engine_hw, servo
            sensor_row = next(c for c in components_service.list() if c.type == 'sensor')
            # Датчик используется только через один объект-владелец; кэширование
            # выполняется в L2 через интервал, заданный в БД.
            from hardware.cached_ultrasonic import CachedUltrasonic
            ultrasonic = CachedUltrasonic(raw_ultrasonic, sensor_row.min_interval_ms or 60)
            runtime.ultrasonic = ultrasonic
            motor = MotorService(engine_hw, engine_hw.motor_ids)
            calibration = CalibrationService(CalibrationRepository(SessionLocal))
            movement = MovementService(motor, ultrasonic, servo,
                MovementRepository(SessionLocal), calibration, CarRepository(SessionLocal), SessionLocal)
            runtime.motor, runtime.movement = motor, movement
    except Exception as exc:
        runtime.hardware_error = f'{type(exc).__name__}: {exc}'
        # API остаётся доступным для диагностики и CRUD компонентов,
        # но все команды управления железом вернут HTTP 503.
    app.state.runtime = runtime
    app.state.idempotency = {}
    try:
        yield
    finally:
        if runtime.motor is not None:
            try: runtime.motor.stop()
            except Exception: pass
        if runtime.engine is not None:
            try: runtime.engine.close()
            except Exception: pass
        if runtime.servo is not None:
            try: runtime.servo.close()
            except Exception: pass
        if runtime.ultrasonic is not None:
            try:
                sensor = getattr(runtime.ultrasonic, 'sensor', None)
                if sensor is not None: sensor.close()
            except Exception: pass

API_DESCRIPTION = (
    'Управление машинкой на Raspberry Pi: 4 мотора, ультразвуковой датчик на серво.\n\n'
    'Запросы движения отвечают сразу (202), само движение идёт в фоне; '
    'одновременно может идти только одно. Если железо не запустилось, '
    'запросы к нему отвечают 503, а БД и компоненты остаются доступны.'
)
app = FastAPI(title='Robot Car API', description=API_DESCRIPTION, version='2.1.0', openapi_tags=TAGS, lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=['*'], allow_credentials=False, allow_methods=['*'], allow_headers=['*'])
app.include_router(movements.router)
app.include_router(hardware.router)
app.include_router(calibration.router)
app.include_router(components.router)

@app.get('/', tags=['root'], summary='Проверка, что API работает')
def root(): return {'name':'Robot Car API','docs':'/docs'}
