import pytest

from models import (
    BaseEntity,
    Component,
    Motor,
    Sensor,
    Servo,
)

from services.component_service import (
    ComponentNotFoundError,
    ComponentValidationError,
    PinAlreadyInUseError,
)


def make_motor(
    name="M1",
    forward=23,
    backward=22,
    pwm=1,
    component_id=None,
):

    values = {
        "name": name,
        "pin_forward": forward,
        "pin_backward": backward,
        "pin_pwm": pwm,
    }

    if component_id is not None:
        values["id"] = component_id

    return Motor(**values)


def test_add_get_and_polymorphic_type(component_service):

    saved_motor = component_service.add(
        make_motor()
    )

    assert saved_motor.id is not None

    found_motor = component_service.get(
        saved_motor.id
    )

    assert isinstance(found_motor, Motor)

    assert found_motor.name == "M1"
    assert found_motor.pin_forward == 23
    assert found_motor.pin_backward == 22
    assert found_motor.pin_pwm == 1

    assert found_motor.type == "motor"


def test_list_components(component_service):

    component_service.add(make_motor())

    component_service.add(
        make_motor(
            "M2",
            21,
            20,
            0,
        )
    )

    component_service.add(
        Servo(
            name="servo",
            pin_servo=5,
        )
    )

    component_service.add(
        Sensor(
            name="ultrasonic",
            pin_trig=14,
            pin_echo=4,
            min_interval_ms=60,
        )
    )

    components = component_service.list()

    assert len(components) == 4

    assert [
        type(component)
        for component in components
    ] == [
        Motor,
        Motor,
        Servo,
        Sensor,
    ]


def test_update_component(component_service):

    saved_motor = component_service.add(
        make_motor()
    )

    original_updated_at = saved_motor.updated_at

    updated_motor = component_service.update(
        saved_motor.id,
        name="M1_updated",
        pin_pwm=12,
    )

    assert updated_motor.updated_at != original_updated_at

    assert updated_motor.name == "M1_updated"
    assert updated_motor.pin_pwm == 12

    assert isinstance(
        component_service.get(saved_motor.id),
        Motor,
    )


def test_update_rejects_fields_from_another_subtype(component_service):

    servo = component_service.add(
        Servo(
            name="servo",
            pin_servo=5,
        )
    )

    with pytest.raises(ComponentValidationError):

        component_service.update(
            servo.id,
            pin_forward=22,
        )


def test_delete_component(component_service):

    saved_motor = component_service.add(
        make_motor()
    )

    assert component_service.delete(saved_motor.id) is True

    assert component_service.list() == []


def test_duplicate_pin_between_different_types(component_service):

    component_service.add(make_motor())

    with pytest.raises(PinAlreadyInUseError):

        component_service.add(
            Servo(
                name="servo",
                pin_servo=23,
            )
        )


def test_duplicate_pins_inside_one_motor(component_service):

    with pytest.raises(PinAlreadyInUseError):

        component_service.add(
            make_motor(
                forward=22,
                backward=22,
            )
        )


def test_invalid_component_name(component_service):

    with pytest.raises(ComponentValidationError):

        component_service.add(
            Motor(
                name=" ",
                pin_forward=21,
                pin_backward=20,
                pin_pwm=0,
            )
        )


def test_invalid_pin(component_service):

    with pytest.raises(ComponentValidationError):

        component_service.add(
            make_motor(
                forward=-1,
            )
        )


def test_invalid_sensor_interval(component_service):

    with pytest.raises(ComponentValidationError):

        component_service.add(
            Sensor(
                name="sensor",
                pin_trig=14,
                pin_echo=4,
                min_interval_ms=0,
            )
        )


def test_component_not_found(component_service):

    with pytest.raises(ComponentNotFoundError):

        component_service.get(999)


def add_robot_components(component_service):

    motors = {
        1: {
            "name": "M1, левый",
            "forward": 23,
            "backward": 22,
            "pwm": 1,
        },

        2: {
            "name": "M2, левый",
            "forward": 21,
            "backward": 20,
            "pwm": 0,
        },

        3: {
            "name": "M3, правый",
            "forward": 25,
            "backward": 24,
            "pwm": 12,
        },

        4: {
            "name": "M4, правый",
            "forward": 27,
            "backward": 26,
            "pwm": 13,
        },
    }

    for motor_id, pins in motors.items():

        component_service.add(
            Motor(
                id=motor_id,
                name=pins["name"],
                pin_forward=pins["forward"],
                pin_backward=pins["backward"],
                pin_pwm=pins["pwm"],
            )
        )

    component_service.add(
        Servo(
            id=5,
            name="ultrasonic_servo",
            pin_servo=5,
        )
    )

    component_service.add(
        Sensor(
            id=6,
            name="ultrasonic_sensor",
            pin_trig=14,
            pin_echo=4,
            min_interval_ms=60,
        )
    )


def test_hardware_config_contract_is_preserved(component_service):

    add_robot_components(component_service)

    motors, ultrasonic, servo = (
        component_service.get_hardware_configs()
    )

    assert sorted(motors) == [1, 2, 3, 4]

    assert motors[1] == {
        "name": "M1, левый",
        "forward": 23,
        "backward": 22,
        "pwm": 1,
        "side": "left",
    }

    assert ultrasonic == {
        "trigger": 14,
        "echo": 4,
    }

    assert servo == {
        "pin": 5,
    }


def test_component_is_query_compatibility_alias(component_service):

    component_service.add(make_motor())

    assert Component is BaseEntity

    assert isinstance(
        component_service.list()[0],
        Component,
    )


def test_update_ignores_irrelevant_null_from_legacy_patch(component_service):

    servo = component_service.add(
        Servo(
            name="servo",
            pin_servo=5,
        )
    )

    updated = component_service.update(
        servo.id,
        pin_forward=None,
        name="servo_v2",
    )

    assert updated.name == "servo_v2"
    assert updated.pin_servo == 5