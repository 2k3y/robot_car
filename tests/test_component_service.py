import pytest

from models.component import Component

from services.component_service import (
    ComponentNotFoundError,
    ComponentValidationError,
    PinAlreadyInUseError
)


def test_add_and_get(component_service):
    """Проверяем добавление компонента и его получение."""

    motor = Component(
        type="motor",
        name="M1",
        pin_forward=23,
        pin_backward=22,
        pin_pwm=1
    )

    # CREATE
    saved_motor = component_service.add(motor)

    assert saved_motor.id is not None

    # READ
    found_motor = component_service.get(saved_motor.id)

    assert found_motor.name == "M1"
    assert found_motor.pin_forward == 23
    assert found_motor.pin_backward == 22
    assert found_motor.pin_pwm == 1


def test_list_components(component_service):
    """Проверяем получение списка компонентов."""

    motor1 = Component(
        type="motor",
        name="M1",
        pin_forward=23,
        pin_backward=22,
        pin_pwm=1
    )

    motor2 = Component(
        type="motor",
        name="M2",
        pin_forward=21,
        pin_backward=20,
        pin_pwm=0
    )

    component_service.add(motor1)
    component_service.add(motor2)

    components = component_service.list()

    assert len(components) == 2


def test_update_component(component_service):
    """Проверяем изменение параметров компонента."""

    motor = Component(
        type="motor",
        name="M1",
        pin_forward=23,
        pin_backward=22,
        pin_pwm=1
    )

    saved_motor = component_service.add(motor)

    # UPDATE
    component_service.update(
        saved_motor.id,
        name="M1_updated",
        pin_pwm=12
    )

    updated_motor = component_service.get(saved_motor.id)

    assert updated_motor.name == "M1_updated"
    assert updated_motor.pin_pwm == 12


def test_delete_component(component_service):
    """Проверяем удаление компонента."""

    motor = Component(
        type="motor",
        name="M1",
        pin_forward=23,
        pin_backward=22,
        pin_pwm=1
    )

    saved_motor = component_service.add(motor)

    # DELETE
    result = component_service.delete(saved_motor.id)

    assert result is True

    assert component_service.list() == []


def test_duplicate_pin(component_service):
    """Проверяем, что нельзя занять уже используемый пин."""

    motor = Component(
        type="motor",
        name="M1",
        pin_forward=23,
        pin_backward=22,
        pin_pwm=1
    )

    component_service.add(motor)

    servo = Component(
        type="servo",
        name="servo",
        pin_servo=23
    )

    with pytest.raises(PinAlreadyInUseError):
        component_service.add(servo)


def test_invalid_component(component_service):
    """Проверяем обязательные параметры компонента."""

    motor = Component(
        type="motor",
        name="M2",
        pin_forward=21
    )

    with pytest.raises(ComponentValidationError):
        component_service.add(motor)


def test_component_not_found(component_service):
    """Проверяем получение несуществующего компонента."""

    with pytest.raises(ComponentNotFoundError):
        component_service.get(999)

def add_robot_components(component_service):

    motors = {
        1: {"name": "M1, левый", "forward": 23, "backward": 22, "pwm": 1},
        2: {"name": "M2, левый", "forward": 21, "backward": 20, "pwm": 0},
        3: {"name": "M3, правый", "forward": 25, "backward": 24, "pwm": 12},
        4: {"name": "M4, правый", "forward": 27, "backward": 26, "pwm": 13},
    }

    for motor_id, pins in motors.items():

        component_service.add(
            Component(
                id=motor_id,
                type="motor",
                name=pins["name"],
                pin_forward=pins["forward"],
                pin_backward=pins["backward"],
                pin_pwm=pins["pwm"]
            )
        )

    component_service.add(
        Component(
            id=5,
            type="servo",
            name="ultrasonic_servo",
            pin_servo=5
        )
    )

    component_service.add(
        Component(
            id=6,
            type="sensor",
            name="ultrasonic_sensor",
            pin_trig=14,
            pin_echo=4,
            min_interval_ms=60
        )
    )

def test_hardware_factory_uses_database(component_service):

    from hardware import create_hardware

    # Заполняем временную БД.
    add_robot_components(component_service)

    # Создаём Fake-оборудование из данных БД.
    engine, ultrasonic, servo = create_hardware(
        fake=True,
        component_service=component_service
    )

    # Проверяем моторы.
    assert engine.motor_ids == [1, 2, 3, 4]

    assert engine.motors_config[1]["forward"] == 23
    assert engine.motors_config[1]["backward"] == 22
    assert engine.motors_config[1]["pwm"] == 1

    # Проверяем ультразвуковой датчик.
    assert ultrasonic.trigger == 14
    assert ultrasonic.echo == 4

    # Проверяем сервопривод.
    assert servo.pin == 5