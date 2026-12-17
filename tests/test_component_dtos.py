from datetime import datetime, timezone
from pathlib import Path
import sys

from pydantic import TypeAdapter


# FastAPI находится в отдельной папке проекта.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

FASTAPI_DIR = PROJECT_ROOT / "fastapi"

if str(FASTAPI_DIR) not in sys.path:
    sys.path.insert(0, str(FASTAPI_DIR))


from app.schemas.api import (  # noqa: E402
    ComponentCreate,
    ComponentOut,
)

from app.routers.components import to_entity  # noqa: E402

from models import Motor, Sensor, Servo  # noqa: E402

from services.component_service import (  # noqa: E402
    ComponentValidationError,
)


def test_create_dtos_accept_old_flat_payload_with_null_irrelevant_fields():

    adapter = TypeAdapter(ComponentCreate)

    payload = adapter.validate_python(
        {
            "type": "motor",
            "name": "M1",

            "pin_forward": 22,
            "pin_backward": 23,
            "pin_pwm": 1,

            "pin_trig": None,
            "pin_echo": None,
            "pin_servo": None,

            "min_interval_ms": None,
        }
    )

    entity = to_entity(payload)

    assert isinstance(entity, Motor)

    assert entity.pin_forward == 22


def test_create_dto_rejects_non_null_fields_of_another_component_type():

    adapter = TypeAdapter(ComponentCreate)

    payload = adapter.validate_python(
        {
            "type": "motor",
            "name": "M1",

            "pin_forward": 22,
            "pin_backward": 23,
            "pin_pwm": 1,

            "pin_servo": 5,
        }
    )

    try:
        to_entity(payload)

    except ComponentValidationError as exc:

        assert "pin_servo" in str(exc)

    else:

        raise AssertionError(
            "Ожидалась ComponentValidationError"
        )


def test_output_dtos_contain_only_fields_for_their_component_type():

    adapter = TypeAdapter(ComponentOut)

    now = datetime.now(timezone.utc)

    entities = [

        Motor(
            id=1,
            name="M1",
            pin_forward=22,
            pin_backward=23,
            pin_pwm=1,
            updated_at=now,
        ),

        Servo(
            id=2,
            name="servo",
            pin_servo=5,
            updated_at=now,
        ),

        Sensor(
            id=3,
            name="ultrasonic",
            pin_trig=14,
            pin_echo=4,
            min_interval_ms=60,
            updated_at=now,
        ),
    ]

    serialized = [
        adapter.validate_python(
            entity,
            from_attributes=True,
        ).model_dump()

        for entity in entities
    ]

    assert set(serialized[0]) == {
        "id",
        "type",
        "name",
        "updated_at",
        "pin_forward",
        "pin_backward",
        "pin_pwm",
    }

    assert set(serialized[1]) == {
        "id",
        "type",
        "name",
        "updated_at",
        "pin_servo",
    }

    assert set(serialized[2]) == {
        "id",
        "type",
        "name",
        "updated_at",
        "pin_trig",
        "pin_echo",
        "min_interval_ms",
    }

    assert all(
        value is not None
        for row in serialized
        for value in row.values()
    )