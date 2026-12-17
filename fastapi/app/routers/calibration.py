from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.dependencies.runtime import get_session
from app.database import SessionLocal
from app.schemas.api import CalibrationCreate, CalibrationOut
from repositories.calibration_repository import CalibrationRepository
from services.calibration_service import CalibrationService
from models.calibration import CalibrationPoint
router=APIRouter(prefix='/calibration',tags=['calibration'])
@router.get('',response_model=list[CalibrationOut])
def list_calibration(session:Session=Depends(get_session)):
    return CalibrationService(CalibrationRepository(SessionLocal)).all()
@router.post('',response_model=CalibrationOut,status_code=201)
def add_calibration(payload:CalibrationCreate,session:Session=Depends(get_session)):
    return CalibrationService(CalibrationRepository(SessionLocal)).add_point(CalibrationPoint(duty_percent=payload.duty_percent,speed=payload.speed_m_s,surface=payload.surface,battery_charge=payload.battery_charge))
