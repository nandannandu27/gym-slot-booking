from fastapi import APIRouter, Depends, HTTPException  # pyright: ignore[reportMissingImports]
from sqlalchemy.orm import Session

from .. import crud, models, schemas
from ..auth import get_current_user, get_current_admin
from ..database import get_db
from ..ws import manager

router = APIRouter(prefix="/api/bookings", tags=["bookings"])


# ---------------------------------------------------------
# USER: GET MY BOOKINGS
# ---------------------------------------------------------
@router.get("/mine", response_model=list[schemas.BookingOut])
def my_bookings(
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    return crud.get_user_bookings(db, user.id)


# ---------------------------------------------------------
# ADMIN: GET ALL BOOKINGS
# ---------------------------------------------------------
@router.get("/admin/all")
def all_bookings(
    db: Session = Depends(get_db),
    admin: models.User = Depends(get_current_admin),
):
    """Return all bookings with user and slot details for administrators."""

    rows = (
        db.query(models.Booking)
        .join(
            models.User,
            models.Booking.user_id == models.User.id,
        )
        .join(
            models.Slot,
            models.Booking.slot_id == models.Slot.id,
        )
        .order_by(models.Booking.created_at.desc())
        .all()
    )

    return [
        {
            "id": booking.id,
            "username": booking.user.username,
            "email": booking.user.email,
            "slot_id": booking.slot_id,
            "slot_label": booking.slot.label,
            "start_time": booking.slot.start_time,
            "end_time": booking.slot.end_time,
            "status": booking.status.value,
            "waitlist_position": booking.waitlist_position,
            "created_at": booking.created_at,
        }
        for booking in rows
    ]


# ---------------------------------------------------------
# USER: BOOK A SLOT
# ---------------------------------------------------------
@router.post(
    "/{slot_id}",
    response_model=schemas.BookingResult,
    status_code=201,
)
async def book(
    slot_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    try:
        booking, message = crud.book_slot(
            db,
            user.id,
            slot_id,
        )

    except crud.SlotFullyBookedByUser as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )

    slot = crud.get_slot(db, slot_id)

    await manager.broadcast_json(
        {
            "type": "slot_updated",
            "slot": schemas.SlotOut.model_validate(slot).model_dump(
                mode="json"
            ),
        }
    )

    return schemas.BookingResult(
        booking=schemas.BookingOut.model_validate(booking),
        message=message,
    )


# ---------------------------------------------------------
# USER: CANCEL A BOOKING
# ---------------------------------------------------------
@router.delete(
    "/{booking_id}",
    response_model=schemas.BookingResult,
)
async def cancel(
    booking_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    try:
        booking, promoted = crud.cancel_booking(
            db,
            user.id,
            booking_id,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )

    slot = crud.get_slot(
        db,
        booking.slot_id,
    )

    await manager.broadcast_json(
        {
            "type": "slot_updated",
            "slot": schemas.SlotOut.model_validate(slot).model_dump(
                mode="json"
            ),
        }
    )

    message = "Booking cancelled"

    if promoted is not None:
        message += (
            f" — user #{promoted.user_id} "
            "was promoted from the waitlist"
        )

    return schemas.BookingResult(
        booking=schemas.BookingOut.model_validate(booking),
        message=message,
    )