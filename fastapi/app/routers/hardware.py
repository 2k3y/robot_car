import threading
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from app.dependencies.runtime import get_runtime
from app.schemas.api import ServoUpdate, MotorRun
from services.motor_service import MotorBusyError
import config

router = APIRouter(tags=['hardware'])


@router.get('/distance')
def distance(runtime=Depends(get_runtime)):
    try:
        return {'distance_cm': runtime.ultrasonic.distance_cm()}
    except Exception as exc:
        raise HTTPException(503, detail={'code': 'SENSOR_UNAVAILABLE', 'message': str(exc)})


@router.put('/servo')
def set_servo(payload: ServoUpdate, runtime=Depends(get_runtime)):
    try:
        runtime.servo.set_angle(payload.angle)
        threading.Event().wait(config.SERVO_SETTLE_S)
        runtime.servo.detach()
        return {'angle': payload.angle}
    except Exception as exc:
        raise HTTPException(503, detail={'code': 'SERVO_UNAVAILABLE', 'message': str(exc)})


@router.post('/motors/{motor_id}/run', status_code=202)
def configure_motor(motor_id: int, payload: MotorRun, request: Request,
                    runtime=Depends(get_runtime),
                    idempotency_key: str | None = Header(default=None, alias='Idempotency-Key')):
    """Сохранить параметры конкретного мотора; физический запуск не производится."""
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


@router.post('/motors/apply', status_code=202)
def apply_motor_settings(runtime=Depends(get_runtime)):
    """Применить все сохранённые настройки как одну группу запуска."""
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


@router.post('/motors/stop')
def stop_motors(runtime=Depends(get_runtime)):
    try:
        if runtime.movement.status() == 'MOVING':
            runtime.movement.stop()
        else:
            runtime.motor.stop()
        return {'status': 'STOPPED'}
    except Exception as exc:
        raise HTTPException(503, detail={'code': 'HARDWARE_ERROR', 'message': str(exc)})
