import platform
import sys
import time

from db.database import SessionLocal

from repositories.component_repository import ComponentRepository
from services.component_service import ComponentService
from services.motor_service import MotorService
from services.movement_service import MovementService

from hardware import create_hardware


def main():

    # По умолчанию всегда Fake.
    # Реальное оборудование только по явной команде --real на Linux.
    fake = not (
        "--real" in sys.argv
        and platform.system() == "Linux"
    )

    if "--real" in sys.argv and fake:
        print("Настоящее оборудование доступно только на Linux.")

    # Подключаемся к БД.
    with SessionLocal() as session:

        repository = ComponentRepository(session)

        component_service = ComponentService(repository)

        # Создаём оборудование на основании БД.
        engine, ultrasonic, servo = create_hardware(
            fake=fake,
            component_service=component_service
        )

        # ID моторов также получаем из оборудования,
        # конфигурация которого загружена из БД.
        motors = MotorService(
            engine,
            motor_ids=engine.motor_ids
        )
        movement = MovementService(motors, ultrasonic, servo)

        try:

            print(
                "Режим:",
                "FAKE" if fake else "REAL"
            )

            print(
                "Расстояние:",
                round(ultrasonic.distance_cm(), 1),
                "см"
            )

            servo.set_angle(90)
            time.sleep(0.5)
            servo.detach()

            for motor_id in engine.motor_ids:

                print(
                    f"Мотор {motor_id}: "
                    "вперёд 50 % на 1 секунду"
                )

                motors.run(
                    motor_id,
                    duty_percent=50,
                    duration_s=1,
                    direction="forward"
                )

                time.sleep(1.2)

            print("Все моторы: вперёд 50 % на 2 секунды")
            movement.start("forward", duty_percent=50, duration_s=2)
            while movement.is_moving():
                time.sleep(0.1)
        finally:

            # Обязательно останавливаем моторы
            # и отпускаем сервопривод.
            motors.stop()
            servo.detach()

    print("Готово!")


if __name__ == "__main__":
    main()