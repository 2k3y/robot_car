from sqlalchemy import func, select

from db.database import SessionLocal

from models import (
    Car,
    Component,
    Movement,
    CalibrationPoint,
    Motor,
    Servo,
    Sensor,
)


def component_details(component):

    if isinstance(component, Motor):

        return {
            "pin_forward": component.pin_forward,
            "pin_backward": component.pin_backward,
            "pin_pwm": component.pin_pwm,
        }

    if isinstance(component, Servo):

        return {
            "pin_servo": component.pin_servo,
        }

    if isinstance(component, Sensor):

        return {
            "pin_trig": component.pin_trig,
            "pin_echo": component.pin_echo,
            "min_interval_ms": component.min_interval_ms,
        }

    return {}


def main():

    with SessionLocal() as session:

        tables = [
            ("car", Car),
            ("component", Component),
            ("movement", Movement),
            ("calibration", CalibrationPoint),
        ]

        print("СОДЕРЖИМОЕ БАЗЫ ДАННЫХ\n")

        for table_name, model in tables:

            count = session.scalar(
                select(func.count()).select_from(model)
            )

            print(f"{table_name}: {count} записей")

        print("\n--- МАШИНКИ ---")

        for car in session.scalars(select(Car)).all():

            print(
                car.id,
                car.name,
                car.wheel_radius,
            )

        print("\n--- КОМПОНЕНТЫ ---")

        components = session.scalars(
            select(Component).order_by(Component.id)
        ).all()

        for component in components:

            print(
                f"ID: {component.id}; "
                f"Тип: {component.type}; "
                f"Название: {component.name}; "
                f"Параметры: {component_details(component)}"
            )

        print("\n--- ДВИЖЕНИЯ ---")

        for movement in session.scalars(select(Movement)).all():

            print(
                movement.id,
                movement.car_id,
                movement.direction,
                movement.speed,
                movement.status,
            )

        print("\n--- КАЛИБРОВКА ---")

        for point in session.scalars(
            select(CalibrationPoint)
        ).all():

            print(
                point.id,
                point.duty_percent,
                point.speed,
                point.surface,
                point.battery_charge,
            )


if __name__ == "__main__":
    main()