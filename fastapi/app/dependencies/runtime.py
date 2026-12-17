from fastapi import Request, HTTPException
from app.database import SessionLocal


def get_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def get_runtime(request: Request):
    runtime = request.app.state.runtime
    if runtime.hardware_error or runtime.engine is None:
        raise HTTPException(status_code=503, detail={
            'code': 'HARDWARE_UNAVAILABLE',
            'message': 'Оборудование недоступно или не инициализировано',
            'reason': runtime.hardware_error or 'GPIO не инициализировано',
        })
    return runtime
