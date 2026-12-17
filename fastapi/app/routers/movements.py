from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.dependencies.runtime import get_session, get_runtime
from app.schemas.api import FollowWallCreate, MovementCreate, MovementOut
from services.movement_service import MovementBusyError, ObstacleTooCloseError, CalibrationUnavailableError
from services.motor_service import MotorBusyError

router=APIRouter(tags=['movements'])

@router.post('/movements', response_model=MovementOut, status_code=status.HTTP_202_ACCEPTED)
def create_movement(payload:MovementCreate, request:Request, session:Session=Depends(get_session), runtime=Depends(get_runtime), idempotency_key:str|None=Header(default=None, alias='Idempotency-Key')):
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

@router.post('/movements/follow-wall', response_model=MovementOut, status_code=status.HTTP_202_ACCEPTED)
def follow_wall(payload: FollowWallCreate, runtime=Depends(get_runtime)):
    """Ехать вдоль стены слева duration_s секунд."""
    try:
        return runtime.movement.start_follow_wall(payload.duration_s)
    except (MovementBusyError, MotorBusyError) as e: raise HTTPException(409, str(e))
    except (ValueError, LookupError) as e: raise HTTPException(400, str(e))

@router.get('/movements/follow-wall/last-log')
def follow_wall_last_log(runtime=Depends(get_runtime)):
    """CSV последнего заезда вдоль стены."""
    path = runtime.movement.last_log_path
    if path is None or not path.is_file(): raise HTTPException(404, 'Лога езды вдоль стены ещё нет')
    return FileResponse(path, media_type='text/csv', filename=path.name)

@router.post('/movements/stop')
def stop_movement(runtime=Depends(get_runtime)):
    runtime.movement.stop(); return {'status':'IDLE'}

@router.get('/movements/{movement_id}',response_model=MovementOut)
def get_movement(movement_id:int, session:Session=Depends(get_session)):
    from models.movement import Movement
    item=session.get(Movement,movement_id)
    if item is None: raise HTTPException(404,'Движение не найдено')
    return item

@router.get('/status')
def get_status(runtime=Depends(get_runtime)):
    return {'status':runtime.movement.status()}
