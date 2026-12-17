from datetime import datetime
from typing import Literal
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
class ComponentCreate(BaseModel):
    type:Literal['motor','servo','sensor']; name:str=Field(min_length=1,max_length=100)
    pin_forward:int|None=None; pin_backward:int|None=None; pin_pwm:int|None=None
    pin_trig:int|None=None; pin_echo:int|None=None; pin_servo:int|None=None; min_interval_ms:int|None=None
class ComponentPatch(BaseModel):
    name:str|None=None; pin_forward:int|None=None; pin_backward:int|None=None; pin_pwm:int|None=None
    pin_trig:int|None=None; pin_echo:int|None=None; pin_servo:int|None=None; min_interval_ms:int|None=None
class ComponentOut(BaseModel):
    id:int; type:str; name:str; pin_forward:int|None; pin_backward:int|None; pin_pwm:int|None
    pin_trig:int|None; pin_echo:int|None; pin_servo:int|None; min_interval_ms:int|None; updated_at:datetime
    model_config=ConfigDict(from_attributes=True)
