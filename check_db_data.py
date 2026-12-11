from sqlalchemy import func, select

from db.database import SessionLocal

from models import (
    Car,
    Component,
    Movement,
    CalibrationPoint
)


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

        cars = session.scalars(select(Car)).all()

        for car in cars:
            print(
                car.id,
                car.name,
                car.wheel_radius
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
                f"Forward: {component.pin_forward}; "
                f"Backward: {component.pin_backward}; "
                f"PWM: {component.pin_pwm}; "
                f"Trig: {component.pin_trig}; "
                f"Echo: {component.pin_echo}; "
                f"Servo: {getattr(component, 'pin_servo', None)}"
            )

        print("\n--- ДВИЖЕНИЯ ---")

        movements = session.scalars(select(Movement)).all()

        for movement in movements:
            print(
                movement.id,
                movement.car_id,
                movement.direction,
                movement.speed,
                movement.status
            )

        print("\n--- КАЛИБРОВКА ---")

        calibration_points = session.scalars(
            select(CalibrationPoint)
        ).all()

        for point in calibration_points:
            print(
                point.id,
                point.duty_percent,
                point.speed,
                point.surface,
                point.battery_charge
            )


if __name__ == "__main__":
    main()