from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.dependencies.runtime import get_session
from app.schemas.api import ComponentCreate,ComponentPatch,ComponentOut
from repositories.component_repository import ComponentRepository
from services.component_service import ComponentService,ComponentNotFoundError,ComponentValidationError,PinAlreadyInUseError
from models.component import Component
router=APIRouter(prefix='/components',tags=['components'])
def service(session): return ComponentService(ComponentRepository(session))
def handle_error(exc):
    if isinstance(exc,ComponentNotFoundError): raise HTTPException(404,str(exc))
    if isinstance(exc,PinAlreadyInUseError): raise HTTPException(409,str(exc))
    raise HTTPException(400,str(exc))
@router.post('',response_model=ComponentOut,status_code=201)
def add_component(payload:ComponentCreate,session:Session=Depends(get_session)):
    try: return service(session).add(Component(**payload.model_dump()))
    except (ComponentNotFoundError,ComponentValidationError,PinAlreadyInUseError) as e: handle_error(e)
@router.get('',response_model=list[ComponentOut])
def list_components(session:Session=Depends(get_session)): return service(session).list()
@router.patch('/{component_id}',response_model=ComponentOut)
def update_component(component_id:int,payload:ComponentPatch,session:Session=Depends(get_session)):
    try: return service(session).update(component_id,**payload.model_dump(exclude_unset=True))
    except (ComponentNotFoundError,ComponentValidationError,PinAlreadyInUseError) as e: handle_error(e)
