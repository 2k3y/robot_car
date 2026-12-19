from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.dependencies.runtime import get_session, get_runtime
from app.docs import BUSY_409, HARDWARE_503
from app.schemas.api import FollowWallCreate, MovementCreate, MovementOut
from services.movement_service import MovementBusyError, ObstacleTooCloseError, CalibrationUnavailableError
from services.motor_service import MotorBusyError

router=APIRouter(tags=['movements'])

@router.post('/movements', response_model=MovementOut, status_code=status.HTTP_202_ACCEPTED,
             summary='Ехать с заданной скоростью',
             responses={**BUSY_409, **HARDWARE_503,
                        400: {'description': 'Неверные параметры или впереди мало места (датчик смотрит прямо, нужен путь + 20 см).'},
                        422: {'description': 'Нет калибровки для такой скорости, или тело запроса не прошло проверку.'}})
def create_movement(payload:MovementCreate, request:Request, session:Session=Depends(get_session), runtime=Depends(get_runtime), idempotency_key:str|None=Header(default=None, alias='Idempotency-Key', description='Повтор запроса с тем же ключом вернёт уже созданное движение, а не начнёт новое.')):
    """Все моторы крутятся с одним ШИМ, который берётся из таблицы калибровки по скорости.

    Перед ездой вперёд серво поворачивает датчик прямо и проверяет, что впереди хватает места.
    Во время езды вперёд машинка останавливается, если до препятствия меньше 20 см.
    Ответ приходит сразу (202), движение идёт в фоне: следите за ним через `GET /movements/{id}`.
    """
    if idempotency_key:
        cached=request.app.state.idempotency.get(('movement',idempotency_key))
        if cached is not None:
            existing=session.get(__import__('models.movement',fromlist=['Movement']).Movement,cached)
            if existing: return existing
    try:
        result=runtime.movement.start(payload.direction,payload.angular_speed,payload.distance_m,payload.duration_s)
    except (MovementBusyError, MotorBusyError) as e: raise HTTPException(409,str(e))
    except ObstacleTooCloseError as e: raise HTTPException(400,str(e))
    except CalibrationUnavailableError as e: raise HTTPException(422,str(e))
    except (ValueError,LookupError) as e: raise HTTPException(400,str(e))
    if idempotency_key: request.app.state.idempotency[('movement',idempotency_key)]=result.id
    return result

@router.post('/movements/follow-wall', response_model=MovementOut, status_code=status.HTTP_202_ACCEPTED,
             summary='Ехать вдоль стены слева',
             responses={**BUSY_409, **HARDWARE_503,
                        400: {'description': 'duration_s вне диапазона: должно быть больше 0 и не больше 30.'}})
def follow_wall(payload: FollowWallCreate, runtime=Depends(get_runtime)):
    """Машинка едет вперёд и держит стену слева на расстоянии 25 см.

    - Серво поворачивает датчик на стену (170°), затем каждые 0,1 с: замер, расчёт, ШИМ левой и правой стороны.
    - Сбойные замеры (скачок больше, чем машинка может проехать вбок за шаг, или дальше 60 см) не влияют на курс.
    - Остановка `WALL_LOST`: ближе 8 см к стене, первый замер дальше 60 см или 5 сбойных замеров подряд.
    - Ответ приходит сразу (202), езда идёт в фоне. Итог — в `GET /movements/{id}`, лог — в `GET /movements/follow-wall/last-log`.

    Параметры регулятора (цель, коэффициенты, базовый ШИМ) задаются в `config.py`: `WALL_*`, `MODEL_*`.
    """
    try:
        return runtime.movement.start_follow_wall(payload.duration_s)
    except (MovementBusyError, MotorBusyError) as e: raise HTTPException(409, str(e))
    except (ValueError, LookupError) as e: raise HTTPException(400, str(e))

@router.get('/movements/follow-wall/last-log', summary='CSV последнего заезда вдоль стены',
            responses={200: {'content': {'text/csv': {}}, 'description': 'CSV, одна строка на шаг цикла (0,1 с).'},
                       404: {'description': 'С момента запуска API заездов вдоль стены ещё не было.'},
                       **HARDWARE_503})
def follow_wall_last_log(runtime=Depends(get_runtime)):
    """Файл лога последнего заезда. После перезапуска API ссылка на него теряется, но сами файлы остаются в `logs/` на машинке.

    Колонки:
    - `k` — номер шага, `t_s` — время от старта, с
    - `distance_cm` — замер датчика, см; `error_cm` — отклонение от цели 25 см
    - `change_cm` — изменение расстояния с последнего принятого замера, см
    - `psi` — измеренный курс к стене, рад (> 0 — от стены); в регулятор идёт не больше ±0,35
    - `delta` — команда поворота (> 0 — от стены); `e_pred` — прогноз отклонения на следующий шаг
    - `left_duty`, `right_duty` — поданный ШИМ сторон, %
    - `sensor_ok` — 1, если замер принят; 0, если отброшен как сбой
    """
    path = runtime.movement.last_log_path
    if path is None or not path.is_file(): raise HTTPException(404, 'Лога езды вдоль стены ещё нет')
    return FileResponse(path, media_type='text/csv', filename=path.name)

@router.post('/movements/stop', summary='Остановить движение', responses={**HARDWARE_503})
def stop_movement(runtime=Depends(get_runtime)):
    """Останавливает моторы и текущее движение. Можно вызывать повторно, ответ всегда `{"status": "IDLE"}`."""
    runtime.movement.stop(); return {'status':'IDLE'}

@router.get('/movements/{movement_id}',response_model=MovementOut, summary='Движение по номеру',
            responses={404: {'description': 'Движения с таким номером нет.'}})
def get_movement(movement_id:int, session:Session=Depends(get_session)):
    """Запись движения: статус, причина остановки, сколько ехали. Работает и без оборудования."""
    from models.movement import Movement
    item=session.get(Movement,movement_id)
    if item is None: raise HTTPException(404,'Движение не найдено')
    return item

@router.get('/status', summary='Состояние машинки', responses={**HARDWARE_503})
def get_status(runtime=Depends(get_runtime)):
    """`IDLE` — стоит, `MOVING` — едет, `ERROR` — последнее движение закончилось ошибкой."""
    return {'status':runtime.movement.status()}
