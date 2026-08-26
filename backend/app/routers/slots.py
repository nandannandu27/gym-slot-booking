from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from .. import crud, models, schemas
from ..auth import get_current_admin
from ..database import get_db
from ..ws import manager

router = APIRouter(prefix="/api/slots", tags=["slots"])


@router.get("", response_model=list[schemas.SlotOut])
def list_slots(db: Session = Depends(get_db)):
    return crud.get_slots(db)


@router.post("", response_model=schemas.SlotOut, status_code=201)
async def create_slot(
    payload: schemas.SlotCreate,
    db: Session = Depends(get_db),
    _admin: models.User = Depends(get_current_admin),
):
    slot = crud.create_slot(db, payload.label, payload.start_time, payload.end_time, payload.capacity)
    await manager.broadcast_json({"type": "slot_created", "slot": schemas.SlotOut.model_validate(slot).model_dump(mode="json")})
    return slot


@router.websocket("/ws")
async def slots_websocket(websocket: WebSocket):
    """
    Clients connect here to receive live push updates whenever any slot's
    remaining capacity changes (booking, cancellation, waitlist promotion),
    so every open browser tab stays in sync without polling.
    """
    await manager.connect(websocket)
    try:
        while True:
            # We don't expect inbound messages; just keep the connection alive.
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
