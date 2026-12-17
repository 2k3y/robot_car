#TODO: здесь реализовать CRUD для компонентов котоыре лежат в конфиге сейчас.
#TODO: а по факту они должны тянуться из бд и тут должны быть методы которые вызывают слой DAO и изменяют параметры

import config
from models.component import Component


PIN_FIELDS = (
    "pin_forward",
    "pin_backward",
    "pin_pwm",
    "pin_trig",
    "pin_echo",
    "pin_servo",
)

FIELDS_BY_TYPE = {
    "motor": {"pin_forward", "pin_backward", "pin_pwm"},
    "servo": {"pin_servo"},
    "sensor": {"pin_trig", "pin_echo"},
}

UPDATE_FIELDS = {
    "name",
    "pin_forward",
    "pin_backward",
    "pin_pwm",
    "pin_trig",
    "pin_echo",
    "pin_servo",
    "min_interval_ms",
}


class ComponentNotFoundError(Exception):
    pass


class ComponentValidationError(ValueError):
    pass


class PinAlreadyInUseError(ValueError):
    pass


def _motor_side(motor: Component) -> str:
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
    """Сервис для управления компонентами машинки."""

    def __init__(self, repository):
        self.repository = repository

    def add(self, component: Component) -> Component:
        """Добавить компонент."""

        self._validate(component)

        return self.repository.add(component)

    def get(self, component_id: int) -> Component:
        """Получить компонент по ID."""

        component = self.repository.get(component_id)

        if component is None:
            raise ComponentNotFoundError(
                f"Компонент {component_id} не найден"
            )

        return component

    def list(self) -> list[Component]:
        """Получить все компоненты."""

        return self.repository.list()

    def update(self, component_id: int, **changes) -> Component:
        """Изменить параметры компонента."""

        component = self.get(component_id)

        for field in changes:
            if field not in UPDATE_FIELDS:
                raise ComponentValidationError(
                    f"Нельзя изменять поле: {field}"
                )

        for field, value in changes.items():
            setattr(component, field, value)

        self._validate(
            component,
            exclude_id=component_id
        )

        return self.repository.update(component)

    def delete(self, component_id: int) -> bool:
        """Удалить компонент."""

        if self.repository.get(component_id) is None:
            raise ComponentNotFoundError(
                f"Компонент {component_id} не найден"
            )

        return self.repository.delete(component_id)

    def _validate(
        self,
        component: Component,
        exclude_id: int | None = None
    ):
        """Проверить параметры компонента и занятость пинов."""

        if component.type not in FIELDS_BY_TYPE:
            raise ComponentValidationError(
                "Тип должен быть motor, servo или sensor"
            )

        if not component.name or not component.name.strip():
            raise ComponentValidationError(
                "Название компонента не может быть пустым"
            )

        required_fields = FIELDS_BY_TYPE[component.type]

        for field in required_fields:
            if getattr(component, field) is None:
                raise ComponentValidationError(
                    f"Для {component.type} необходимо заполнить {field}"
                )

        for field in PIN_FIELDS:
            value = getattr(component, field)

            if value is not None:
                if type(value) is not int or value < 0:
                    raise ComponentValidationError(
                        f"{field} должен быть неотрицательным целым числом"
                    )

                if field not in required_fields:
                    raise ComponentValidationError(
                        f"Поле {field} не используется для {component.type}"
                    )

        # Проверяем, что один компонент не использует
        # один и тот же GPIO для двух разных сигналов.
        pins = [
            getattr(component, field)
            for field in PIN_FIELDS
            if getattr(component, field) is not None
        ]

        if len(pins) != len(set(pins)):
            raise PinAlreadyInUseError(
                "Один GPIO назначен нескольким сигналам компонента"
            )

        # Проверяем, не занят ли пин другим компонентом.
        for existing in self.repository.list():

            if existing.id == exclude_id:
                continue

            existing_pins = {
                getattr(existing, field)
                for field in PIN_FIELDS
                if getattr(existing, field) is not None
            }

            intersection = set(pins) & existing_pins

            if intersection:
                raise PinAlreadyInUseError(
                    f"GPIO {sorted(intersection)} уже используется"
                )

        if component.min_interval_ms is not None:
            if component.min_interval_ms <= 0:
                raise ComponentValidationError(
                    "min_interval_ms должен быть больше нуля"
                )

    def get_hardware_configs(self):
        """
        Подготовить конфигурации моторов, серво
        и датчика из записей БД.
        """

        components = self.repository.list()

        motors = sorted(
            (c for c in components if c.type == "motor"),
            key=lambda c: c.id
        )

        servos = [c for c in components if c.type == "servo"]
        sensors = [c for c in components if c.type == "sensor"]

        if not motors:
            raise ComponentValidationError(
                "В БД не найдены моторы"
            )

        if len(servos) != 1 or len(sensors) != 1:
            raise ComponentValidationError(
                "В БД должен быть один серво и один датчик"
            )

        motor_config = {}

        for motor in motors:

            if any(
                getattr(motor, field) is None
                for field in FIELDS_BY_TYPE["motor"]
            ):
                raise ComponentValidationError(
                    f"Не заполнены пины мотора {motor.name}"
                )

            motor_config[motor.id] = {
                "name": motor.name,
                "forward": motor.pin_forward,
                "backward": motor.pin_backward,
                "pwm": motor.pin_pwm,
                "side": _motor_side(motor),
            }

        servo = servos[0]
        sensor = sensors[0]

        ultrasonic_config = {
            "trigger": sensor.pin_trig,
            "echo": sensor.pin_echo,
        }

        servo_config = {
            "pin": servo.pin_servo,
        }

        return motor_config, ultrasonic_config, servo_config