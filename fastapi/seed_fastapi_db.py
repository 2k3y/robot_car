"""Однократное первоначальное заполнение fastapi/data/db.sqlite3.
Запуск: python seed_fastapi_db.py. После запуска конфигурация железа читается только из БД.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config
from app.database import Base, engine, SessionLocal
from models import Car, Component
from sqlalchemy import select
Base.metadata.create_all(bind=engine)
with SessionLocal() as session:
    if session.scalar(select(Car).limit(1)) is None:
        session.add(Car(name='robot_car', wheel_radius=33.75))
    if session.scalar(select(Component).limit(1)) is None:
        for motor_id, pins in config.MOTORS.items():
            session.add(Component(id=motor_id,type='motor',name=pins['name'],pin_forward=pins['forward'],pin_backward=pins['backward'],pin_pwm=pins['pwm']))
        session.add(Component(id=5,type='servo',name='ultrasonic_servo',pin_servo=config.SERVO['pin']))
        session.add(Component(id=6,type='sensor',name='ultrasonic_sensor',pin_trig=config.ULTRASONIC['trigger'],pin_echo=config.ULTRASONIC['echo'],min_interval_ms=60))
    session.commit()
print('БД инициализирована:', Path(__file__).resolve().parent/'data'/'db.sqlite3')
