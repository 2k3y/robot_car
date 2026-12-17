from fastapi import APIRouter, Depends, HTTPException

from sqlalchemy.orm import Session

from app.dependencies.runtime import get_session

from app.schemas.api import (
    ComponentCreate,
    ComponentPatch,
    ComponentOut,
)

from models import Motor, Sensor, Servo

from repositories.component_repository import ComponentRepository

from services.component_service import (
    ComponentService,
    ComponentNotFoundError,
    ComponentValidationError,
    PinAlreadyInUseError,
)


router = APIRouter(
    prefix="/components",
    tags=["components"],
)


def service(session: Session) -> ComponentService:
    return ComponentService(
        ComponentRepository(session)
    )


def handle_error(exc: Exception) -> None:

    if isinstance(exc, ComponentNotFoundError):
        raise HTTPException(
            404,
            str(exc),
        )

    if isinstance(exc, PinAlreadyInUseError):
        raise HTTPException(
            409,
            str(exc),
        )

    raise HTTPException(
        400,
        str(exc),
    )


def to_entity(payload: ComponentCreate):
    """
    Преобразовать входящий DTO
    в соответствующую ORM-сущность.
    """

    data = payload.model_dump()

    entity_type = data.pop("type")

    entity_class = {
        "motor": Motor,
        "servo": Servo,
        "sensor": Sensor,
    }[entity_type]

    # Разрешённые поля конкретного класса.
    allowed = {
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
    }[entity_class]

    # Старые клиенты могли передавать поля
    # других типов со значением None.
    # Их игнорируем.
    #
    # Но реальные несовместимые значения отклоняем.
    unexpected = {
        key: value
        for key, value in (payload.model_extra or {}).items()
        if value is not None and key not in allowed
    }

    if unexpected:
        raise ComponentValidationError(
            f"Поля {sorted(unexpected)} "
            f"не поддерживаются для типа {entity_type}"
        )

    return entity_class(
        **{
            key: value
            for key, value in data.items()
            if key in allowed
        }
    )


@router.post(
    "",
    response_model=ComponentOut,
    status_code=201,
)
def add_component(
    payload: ComponentCreate,
    session: Session = Depends(get_session),
):

    try:
        return service(session).add(
            to_entity(payload)
        )

    except (
        ComponentNotFoundError,
        ComponentValidationError,
        PinAlreadyInUseError,
    ) as exc:

        handle_error(exc)


@router.get(
    "",
    response_model=list[ComponentOut],
)
def list_components(
    session: Session = Depends(get_session),
):

    return service(session).list()


@router.patch(
    "/{component_id}",
    response_model=ComponentOut,
)
def update_component(
    component_id: int,
    payload: ComponentPatch,
    session: Session = Depends(get_session),
):

    try:
        return service(session).update(
            component_id,
            **payload.model_dump(
                exclude_unset=True
            ),
        )

    except (
        ComponentNotFoundError,
        ComponentValidationError,
        PinAlreadyInUseError,
    ) as exc:

        handle_error(exc)