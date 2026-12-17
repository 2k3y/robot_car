from datetime import datetime
from typing import Annotated, Literal, Union
from pydantic import BaseModel, ConfigDict, Field, model_validator

class MovementCreate(BaseModel):
    direction: Literal['forward','backward']
    angular_speed: float = Field(gt=0)
    distance_m: float | None = Field(default=None, gt=0)
    duration_s: float | None = Field(default=None, gt=0)
    @model_validator(mode='after')
    def one_target(self):
        if (self.distance_m is None) == (self.duration_s is None): raise ValueError('Укажите ровно одно: distance_m или duration_s')
        return self
class FollowWallCreate(BaseModel):
    duration_s: float  # проверяет сервис: <=0 или >MAX_DURATION_S -> 400
class MovementOut(BaseModel):
    id:int; car_id:int; direction:str; speed:float; target_distance:float|None
    target_duration:float|None; actual_duration:float|None; status:str; stop_reason:str|None; created_at:datetime
    model_config=ConfigDict(from_attributes=True)
class CalibrationCreate(BaseModel):
    duty_percent:float=Field(ge=30,le=100); speed_m_s:float=Field(gt=0)
    surface:str=Field(min_length=1,max_length=100); battery_charge:float|None=Field(default=None,gt=0)
class CalibrationOut(BaseModel):
    id:int; duty_percent:float; speed:float; surface:str; battery_charge:float|None; measured_at:datetime
    model_config=ConfigDict(from_attributes=True)
class ServoUpdate(BaseModel): angle:int=Field(ge=0,le=180)
class MotorRun(BaseModel):
    duty_percent:float=Field(ge=30,le=100); duration_s:float=Field(gt=0,le=30); direction:Literal['forward','backward']='forward'
class ComponentCreateBase(BaseModel):
    name: str = Field(
        min_length=1,
        max_length=100,
    )

    model_config = ConfigDict(
        extra="allow"
    )


class MotorCreate(ComponentCreateBase):
    type: Literal["motor"]

    pin_forward: int | None = None
    pin_backward: int | None = None
    pin_pwm: int | None = None


class ServoCreate(ComponentCreateBase):
    type: Literal["servo"]

    pin_servo: int | None = None


class SensorCreate(ComponentCreateBase):
    type: Literal["sensor"]

    pin_trig: int | None = None
    pin_echo: int | None = None
    min_interval_ms: int | None = 60


# POST использует один внешний формат:
# type + параметры конкретного компонента.
#
# По значению type Pydantic автоматически
# выбирает правильную модель.

ComponentCreate = Annotated[
    Union[
        MotorCreate,
        ServoCreate,
        SensorCreate,
    ],
    Field(discriminator="type"),
]


class ComponentOutBase(BaseModel):
    id: int
    name: str
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


class MotorOut(ComponentOutBase):
    type: Literal["motor"]

    pin_forward: int
    pin_backward: int
    pin_pwm: int


class ServoOut(ComponentOutBase):
    type: Literal["servo"]

    pin_servo: int


class SensorOut(ComponentOutBase):
    type: Literal["sensor"]

    pin_trig: int
    pin_echo: int
    min_interval_ms: int


# В ответе возвращается только набор полей
# конкретного типа компонента.

ComponentOut = Annotated[
    Union[
        MotorOut,
        ServoOut,
        SensorOut,
    ],
    Field(discriminator="type"),
]


class ComponentPatch(BaseModel):
    name: str | None = None

    pin_forward: int | None = None
    pin_backward: int | None = None
    pin_pwm: int | None = None

    pin_trig: int | None = None
    pin_echo: int | None = None

    pin_servo: int | None = None

    min_interval_ms: int | None = None