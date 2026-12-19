from datetime import datetime
from typing import Annotated, Literal, Union
from pydantic import BaseModel, ConfigDict, Field, model_validator

class MovementCreate(BaseModel):
    direction: Literal['forward','backward'] = Field(description='Направление: вперёд или назад.')
    angular_speed: float = Field(gt=0, description='Угловая скорость колёс, рад/с. Скорость машинки = angular_speed × радиус колеса.', examples=[10.0])
    distance_m: float | None = Field(default=None, gt=0, description='Сколько проехать, м. Указывается либо distance_m, либо duration_s.', examples=[0.5])
    duration_s: float | None = Field(default=None, gt=0, description='Сколько ехать, с (не больше 30). Указывается либо distance_m, либо duration_s.')
    @model_validator(mode='after')
    def one_target(self):
        if (self.distance_m is None) == (self.duration_s is None): raise ValueError('Укажите ровно одно: distance_m или duration_s')
        return self
class FollowWallCreate(BaseModel):
    # Range is checked by the service: <=0 or >MAX_DURATION_S -> 400
    duration_s: float = Field(description='Сколько ехать вдоль стены, с: больше 0 и не больше 30.', examples=[7])
class MovementOut(BaseModel):
    id: int = Field(description='Номер движения.')
    car_id: int
    direction: str = Field(description='forward или backward. Езда вдоль стены всегда forward.')
    speed: float = Field(description='Скорость, м/с. Для езды вдоль стены это модельная скорость MODEL_V_CM_S из config.py, а не замер.')
    target_distance: float | None = Field(description='Заданный путь, м. У езды вдоль стены пусто.')
    target_duration: float | None = Field(description='Заданное время, с.')
    actual_duration: float | None = Field(description='Сколько реально ехали, с. Пусто, пока движение идёт.')
    status: str = Field(description='RUNNING — едет; DONE — доехала; STOPPED — остановлена (см. stop_reason); FAILED — ошибка.')
    stop_reason: str | None = Field(description=(
        'COMPLETED — время или путь вышли; USER — нажали стоп; OBSTACLE — препятствие впереди '
        '(обычная езда); WALL_LOST — езда вдоль стены остановлена: ближе 8 см, первый замер дальше 60 см '
        'или 5 сбойных замеров подряд; ERROR — ошибка железа или кода.'))
    created_at: datetime
    model_config=ConfigDict(from_attributes=True)
class CalibrationCreate(BaseModel):
    duty_percent: float = Field(ge=30, le=100, description='ШИМ, % (30–100).', examples=[50])
    speed_m_s: float = Field(gt=0, description='Измеренная скорость при этом ШИМ, м/с.', examples=[0.45])
    surface: str = Field(min_length=1, max_length=100, description='Поверхность, на которой мерили.', examples=['ламинат'])
    battery_charge: float | None = Field(default=None, gt=0, description='Заряд батареи при замере, если известен.')
class CalibrationOut(BaseModel):
    id:int; duty_percent:float; speed:float; surface:str; battery_charge:float|None; measured_at:datetime
    model_config=ConfigDict(from_attributes=True)
class ServoUpdate(BaseModel):
    angle: int = Field(ge=0, le=180, description='Угол серво датчика, градусы: 90 — прямо, 170 — влево (на стену), 10 — вправо.', examples=[170])
class MotorRun(BaseModel):
    duty_percent: float = Field(ge=30, le=100, description='ШИМ, % (30–100). Ниже 30 мотор может не тронуться.', examples=[47])
    duration_s: float = Field(gt=0, le=30, description='Сколько крутить, с (больше 0, не больше 30).', examples=[2])
    direction: Literal['forward','backward'] = Field(default='forward', description='Направление вращения.')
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