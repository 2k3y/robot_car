import threading
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from app.dependencies.runtime import get_runtime
from app.docs import HARDWARE_503
from app.schemas.api import ServoUpdate, MotorRun
from services.motor_service import MotorBusyError
import config

router = APIRouter(tags=['hardware'])


@router.get('/distance', summary='Расстояние до препятствия',
            responses={503: {'description': 'Датчик не ответил (`SENSOR_UNAVAILABLE`) или оборудование недоступно.'}})
def distance(runtime=Depends(get_runtime)):
    """Замер ультразвукового датчика, см: `{"distance_cm": 24.3}`.

    Это медиана последних замеров (их число — `ULTRASONIC_QUEUE_LEN` в `config.py`), новый замер раз в ~0,06 с.
    Датчик смотрит туда, куда повёрнуто серво. После перезапуска API серво стоит в начальном положении, а не на стене.
    """
    try:
        return {'distance_cm': runtime.ultrasonic.distance_cm()}
    except Exception as exc:
        raise HTTPException(503, detail={'code': 'SENSOR_UNAVAILABLE', 'message': str(exc)})


@router.put('/servo', summary='Повернуть датчик',
            responses={503: {'description': 'Серво не ответило (`SERVO_UNAVAILABLE`) или оборудование недоступно.'}})
def set_servo(payload: ServoUpdate, runtime=Depends(get_runtime)):
    """Поворачивает серво с датчиком и отпускает его через 0,6 с. Ответ: `{"angle": 170}`."""
    try:
        runtime.servo.set_angle(payload.angle)
        threading.Event().wait(config.SERVO_SETTLE_S)
        runtime.servo.detach()
        return {'angle': payload.angle}
    except Exception as exc:
        raise HTTPException(503, detail={'code': 'SERVO_UNAVAILABLE', 'message': str(exc)})


@router.post('/motors/{motor_id}/run', status_code=202, summary='Подготовить запуск мотора',
             responses={**HARDWARE_503,
                        404: {'description': 'Мотора с таким номером нет (`MOTOR_NOT_FOUND`).'},
                        400: {'description': 'Время больше лимита (`DURATION_LIMIT`).'},
                        500: {'description': 'Не удалось сохранить настройки в файл (`SETTINGS_SAVE_FAILED`).'}})
def configure_motor(motor_id: int, payload: MotorRun, request: Request,
                    runtime=Depends(get_runtime),
                    idempotency_key: str | None = Header(default=None, alias='Idempotency-Key')):
    """Сохраняет параметры мотора, но не запускает его. Запуск всех подготовленных моторов: `POST /motors/apply`.

    Номера моторов: 1 — левый задний, 2 — левый передний, 3 — правый передний, 4 — правый задний.
    Повтор с тем же `Idempotency-Key` не перезаписывает настройки.
    """
    key = ('motor_config', idempotency_key) if idempotency_key else None
    if key and key in request.app.state.idempotency:
        return {'status': 'SAVED', 'motor_id': motor_id, 'replayed': True}
    if motor_id not in runtime.motor.motor_ids:
        raise HTTPException(404, detail={'code': 'MOTOR_NOT_FOUND', 'message': f'Мотор {motor_id} не найден'})
    if payload.duration_s > config.MAX_DURATION_S:
        raise HTTPException(400, detail={'code': 'DURATION_LIMIT', 'message': 'Время превышает лимит'})
    try:
        saved = runtime.settings_store.put(motor_id, payload.model_dump())
    except (OSError, ValueError) as exc:
        raise HTTPException(500, detail={'code': 'SETTINGS_SAVE_FAILED', 'message': str(exc)})
    if key:
        request.app.state.idempotency[key] = True
    return {'status': 'SAVED', 'motor_id': motor_id, 'configured_motors': sorted(saved)}


@router.post('/motors/apply', status_code=202, summary='Запустить подготовленные моторы',
             responses={**HARDWARE_503,
                        409: {'description': 'Нет подготовленных настроек (`NO_PENDING_SETTINGS`), моторы уже крутятся или идёт движение (`MOTOR_BUSY`).'},
                        404: {'description': 'В настройках есть неизвестный мотор (`MOTOR_NOT_FOUND`).'},
                        400: {'description': 'Неверные параметры (`INVALID_MOTOR_SETTINGS`).'},
                        500: {'description': 'Не удалось прочитать или очистить файл настроек.'}})
def apply_motor_settings(runtime=Depends(get_runtime)):
    """Запускает все моторы из `POST /motors/{motor_id}/run` одновременно, каждый со своим ШИМ и временем.

    После запуска настройки очищаются. Пример: моторы 1 и 2 на 47 %, 3 и 4 на 50 %, по 2 с: так проверяют скорость по прямой.
    """
    try:
        settings = runtime.settings_store.all()
    except (OSError, ValueError) as exc:
        raise HTTPException(500, detail={'code': 'SETTINGS_READ_FAILED', 'message': str(exc)})
    if not settings:
        raise HTTPException(409, detail={'code': 'NO_PENDING_SETTINGS', 'message': 'Нет сохранённых настроек моторов'})
    unknown = sorted(set(settings) - set(runtime.motor.motor_ids))
    if unknown:
        raise HTTPException(404, detail={'code': 'MOTOR_NOT_FOUND', 'message': f'В JSON указаны неизвестные моторы: {unknown}'})
    # Во время движения (в т.ч. вдоль стены) таймеров моторов нет, проверяем явно
    if runtime.movement.status() == 'MOVING':
        raise HTTPException(409, detail={'code': 'MOTOR_BUSY', 'message': 'Идёт движение'})
    try:
        # Сервис сначала проверяет всю группу, затем запускает все указанные моторы.
        runtime.motor.run_many(settings)
        runtime.settings_store.clear_if_unchanged(settings)
    except MotorBusyError as exc:
        raise HTTPException(409, detail={'code': 'MOTOR_BUSY', 'message': str(exc)})
    except KeyError as exc:
        raise HTTPException(404, detail={'code': 'MOTOR_NOT_FOUND', 'message': str(exc)})
    except ValueError as exc:
        raise HTTPException(400, detail={'code': 'INVALID_MOTOR_SETTINGS', 'message': str(exc)})
    except OSError as exc:
        # При невозможности очистить файл оставляем настройки для диагностики;
        # моторы уже запущены, повторный apply вернёт 409 пока они работают.
        raise HTTPException(500, detail={'code': 'SETTINGS_CLEAR_FAILED', 'message': str(exc)})
    except Exception as exc:
        raise HTTPException(503, detail={'code': 'HARDWARE_ERROR', 'message': str(exc)})
    return {'status': 'RUNNING', 'motors': sorted(settings), 'settings_cleared': True}


@router.post('/motors/stop', summary='Остановить моторы', responses={**HARDWARE_503})
def stop_motors(runtime=Depends(get_runtime)):
    """Останавливает все моторы, а если идёт движение, то и его. Можно вызывать повторно."""
    try:
        if runtime.movement.status() == 'MOVING':
            runtime.movement.stop()
        else:
            runtime.motor.stop()
        return {'status': 'STOPPED'}
    except Exception as exc:
        raise HTTPException(503, detail={'code': 'HARDWARE_ERROR', 'message': str(exc)})
