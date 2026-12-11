import config

from sqlalchemy import select

from db.database import SessionLocal

from models.component import Component
from models.car import Car

from repositories.component_repository import ComponentRepository
from services.component_service import ComponentService


def seed_database():

    with SessionLocal() as session:

        # Создаём запись о машинке, если её ещё нет.
        car = session.scalar(
            select(Car).where(Car.name == "robot_car")
        )

        if car is None:

            car = Car(
                name="robot_car",
                wheel_radius=33.75
            )

            session.add(car)
            session.commit()

            print("Машинка добавлена в БД.")

        # Создаём сервис компонентов.
        repository = ComponentRepository(session)
        service = ComponentService(repository)

        # Не допускаем повторного добавления.
        if service.list():

            print("Компоненты уже существуют. Заполнение пропущено.")
            return

        # Добавляем четыре мотора из config.py.
        for motor_id, pins in config.MOTORS.items():

            motor = Component(
                id=motor_id,
                type="motor",
                name=pins["name"],
                pin_forward=pins["forward"],
                pin_backward=pins["backward"],
                pin_pwm=pins["pwm"]
            )

            service.add(motor)

        # Добавляем сервопривод.
        servo = Component(
            id=5,
            type="servo",
            name="ultrasonic_servo",
            pin_servo=config.SERVO["pin"]
        )

        service.add(servo)

        # Добавляем ультразвуковой датчик.
        sensor = Component(
            id=6,
            type="sensor",
            name="ultrasonic_sensor",
            pin_trig=config.ULTRASONIC["trigger"],
            pin_echo=config.ULTRASONIC["echo"],
            min_interval_ms=60
        )

        service.add(sensor)

        print("Все компоненты успешно добавлены")


if __name__ == "__main__":
    seed_database()