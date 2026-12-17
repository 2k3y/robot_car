from datetime import datetime, timezone

import config
from models.component import BaseEntity
from models.motor import Motor
from models.sensor import Sensor
from models.servo import Servo


COMPONENT_FIELDS = {
    Motor: {
        "pin_forward",
        "pin_backward",
        "pin_pwm",
    },

    Servo: {
        "pin_servo",
    },

    Sensor: {
        "pin_trig",
        "pin_echo",
    },
}


UPDATE_FIELDS_BY_CLASS = {
    Motor: {
        "name",
        "pin_forward",
        "pin_backward",
        "pin_pwm",
    },

    Servo: {
        "name",
        "pin_servo",
    },

    Sensor: {
        "name",
        "pin_trig",
        "pin_echo",
        "min_interval_ms",
    },
}


class ComponentNotFoundError(Exception):
    pass


class ComponentValidationError(ValueError):
    pass


class PinAlreadyInUseError(ValueError):
    pass


def _motor_side(motor: Motor) -> str:
    """Сторона мотора (left/right): в БД её нет, берём из config.MOTORS по id.

    id моторов в БД совпадают с ключами config.MOTORS (db/seed.py, fastapi/seed_fastapi_db.py).
    """
    pins = config.MOTORS.get(motor.id)
    if pins is None or pins.get("side") not in ("left", "right"):
        raise ComponentValidationError(
            f"Мотор {motor.id} ({motor.name}): нет стороны left/right в config.MOTORS"
        )
    return str(pins["side"])


class ComponentService:
    """
    CRUD, валидация и подготовка конфигурации GPIO из БД.
    """

    def __init__(self, repository):
        self.repository = repository

    def add(self, component: BaseEntity) -> BaseEntity:
        self._validate(component)

        return self.repository.add(component)

    def get(self, component_id: int) -> BaseEntity:
        component = self.repository.get(component_id)

        if component is None:
            raise ComponentNotFoundError(
                f"Компонент {component_id} не найден"
            )

        return component

    def list(self) -> list[BaseEntity]:
        return self.repository.list()

    def update(self, component_id: int, **changes) -> BaseEntity:
        component = self.get(component_id)

        allowed_fields = UPDATE_FIELDS_BY_CLASS.get(type(component))

        if allowed_fields is None:
            raise ComponentValidationError(
                f"Не поддерживается тип компонента: {component.type}"
            )

        changed = False

        for field, value in changes.items():

            if field not in allowed_fields:

                # Совместимость со старым PATCH DTO:
                # посторонние поля со значением None игнорируются.
                if value is None:
                    continue

                raise ComponentValidationError(
                    f"Поле {field} не поддерживается "
                    f"компонентом типа {component.type}"
                )

            setattr(component, field, value)
            changed = True

        self._validate(
            component,
            exclude_id=component_id,
        )

        # При наследовании SQLAlchemy обновление пина может затронуть
        # только дочернюю таблицу. Поэтому updated_at обновляем явно.
        if changed:
            component.updated_at = datetime.now(timezone.utc)

        return self.repository.update(component)

    def delete(self, component_id: int) -> bool:

        if self.repository.get(component_id) is None:
            raise ComponentNotFoundError(
                f"Компонент {component_id} не найден"
            )

        return self.repository.delete(component_id)

    def _validate(
        self,
        component: BaseEntity,
        exclude_id: int | None = None,
    ) -> None:
        """
        Проверить тип, обязательные параметры
        и глобальную уникальность GPIO.
        """

        component_class = type(component)

        if component_class not in COMPONENT_FIELDS:
            raise ComponentValidationError(
                "Поддерживаются только Motor, Servo и Sensor"
            )

        if not component.name or not component.name.strip():
            raise ComponentValidationError(
                "Название компонента не может быть пустым"
            )

        required_fields = COMPONENT_FIELDS[component_class]

        # Проверяем обязательные характеристики.
        for field in required_fields:

            if getattr(component, field) is None:
                raise ComponentValidationError(
                    f"Для {component.type} необходимо заполнить {field}"
                )

        # Получаем только GPIO конкретного типа.
        pins = list(component.gpio_pins())

        # Проверяем корректность GPIO.
        for pin in pins:

            if type(pin) is not int or pin < 0:
                raise ComponentValidationError(
                    "GPIO должен быть неотрицательным целым числом"
                )

        # Один компонент не может использовать один GPIO
        # для нескольких разных сигналов.
        if len(pins) != len(set(pins)):
            raise PinAlreadyInUseError(
                "Один GPIO назначен нескольким сигналам компонента"
            )

        # Проверяем пересечение с другими компонентами.
        for existing in self.repository.list():

            if existing.id == exclude_id:
                continue

            intersection = (
                set(pins) & set(existing.gpio_pins())
            )

            if intersection:
                raise PinAlreadyInUseError(
                    f"GPIO {sorted(intersection)} уже используется"
                )

        # Специальная проверка датчика.
        if isinstance(component, Sensor):

            if component.min_interval_ms is None:
                component.min_interval_ms = 60

            elif component.min_interval_ms <= 0:
                raise ComponentValidationError(
                    "min_interval_ms должен быть больше нуля"
                )

    def get_hardware_configs(self):
        """
        Вернуть тот же контракт, который ожидает hardware.create_hardware().
        """

        components = self.repository.list()

        motors = sorted(
            (
                component
                for component in components
                if isinstance(component, Motor)
            ),
            key=lambda component: component.id,
        )

        servos = [
            component
            for component in components
            if isinstance(component, Servo)
        ]

        sensors = [
            component
            for component in components
            if isinstance(component, Sensor)
        ]

        if not motors:
            raise ComponentValidationError(
                "В БД не найдены моторы"
            )

        if len(servos) != 1 or len(sensors) != 1:
            raise ComponentValidationError(
                "В БД должен быть один серво и один датчик"
            )

        motor_config = {
            motor.id: {
                "name": motor.name,
                "forward": motor.pin_forward,
                "backward": motor.pin_backward,
                "pwm": motor.pin_pwm,
                "side": _motor_side(motor),
            }
            for motor in motors
        }

        sensor = sensors[0]
        servo = servos[0]

        ultrasonic_config = {
            "trigger": sensor.pin_trig,
            "echo": sensor.pin_echo,
        }

        servo_config = {
            "pin": servo.pin_servo,
        }

        return (
            motor_config,
            ultrasonic_config,
            servo_config,
        )