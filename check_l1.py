import atexit
import platform
import sys
import time

from hardware import create_hardware
from services.motor_service import MotorService

fake = "--fake" in sys.argv or platform.system() != "Linux"
engine, ultrasonic, servo = create_hardware(fake=fake)
motors = MotorService(engine)

atexit.register(motors.stop)  # при выходе моторы точно встанут

print("Расстояние:", round(ultrasonic.distance_cm(), 1), "см")

servo.set_angle(90)
time.sleep(0.5)
servo.detach()

for motor_id in (1, 2, 3, 4):
    print(f"Мотор {motor_id}: вперёд 50 % на 1 с")
    motors.run(motor_id, duty_percent=50, duration_s=1, direction="forward")
    time.sleep(1.2)

motors.stop()
print("Готово")