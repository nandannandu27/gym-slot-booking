from typing import Optional, Tuple

from sqlalchemy import update
from sqlalchemy.orm import Session

from . import models
from .models import BookingStatus


class SlotFullyBookedByUser(Exception):
    """Raised when a user tries to book/join-waitlist for a slot they already hold."""


def get_slots(db: Session):
    return db.query(models.Slot).order_by(models.Slot.start_time).all()


def get_slot(db: Session, slot_id: int) -> Optional[models.Slot]:
    return db.query(models.Slot).filter(models.Slot.id == slot_id).first()


def create_slot(db: Session, label: str, start_time, end_time, capacity: int) -> models.Slot:
    slot = models.Slot(
        label=label, start_time=start_time, end_time=end_time,
        capacity=capacity, booked_count=0,
    )
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return slot


def _user_active_booking(db: Session, user_id: int, slot_id: int) -> Optional[models.Booking]:
    return (
        db.query(models.Booking)
        .filter(
            models.Booking.user_id == user_id,
            models.Booking.slot_id == slot_id,
            models.Booking.status.in_([BookingStatus.BOOKED, BookingStatus.WAITLISTED]),
        )
        .first()
    )


def book_slot(db: Session, user_id: int, slot_id: int) -> Tuple[models.Booking, str]:
    """
    Atomically books a slot, or places the user on the waitlist if it's full.

    Concurrency safety: instead of "read booked_count, check < capacity, then write"
    (which races under concurrent requests), we issue a single conditional UPDATE
    statement whose WHERE clause re-checks capacity at write time. The database
    guarantees only ONE such UPDATE can win the race for the very last spot, so
    booked_count can never exceed capacity even with many simultaneous requests.
    """
    slot = get_slot(db, slot_id)
    if slot is None:
        raise ValueError("Slot not found")

    existing = _user_active_booking(db, user_id, slot_id)
    if existing:
        raise SlotFullyBookedByUser("You already have an active booking or waitlist spot for this slot")

    result = db.execute(
        update(models.Slot)
        .where(models.Slot.id == slot_id, models.Slot.booked_count < models.Slot.capacity)
        .values(booked_count=models.Slot.booked_count + 1)
    )

    if result.rowcount == 1:
        booking = models.Booking(user_id=user_id, slot_id=slot_id, status=BookingStatus.BOOKED)
        db.add(booking)
        db.commit()
        db.refresh(booking)
        return booking, "Slot booked successfully"

    # Slot is full -> add to waitlist, positioned after existing waitlisted users
    current_waitlist_count = (
        db.query(models.Booking)
        .filter(models.Booking.slot_id == slot_id, models.Booking.status == BookingStatus.WAITLISTED)
        .count()
    )
    booking = models.Booking(
        user_id=user_id,
        slot_id=slot_id,
        status=BookingStatus.WAITLISTED,
        waitlist_position=current_waitlist_count + 1,
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return booking, "Slot is full — you've been added to the waitlist"


def cancel_booking(db: Session, user_id: int, booking_id: int) -> Tuple[models.Booking, Optional[models.Booking]]:
    """
    Cancels a booking. If the cancelled booking held an active seat, that seat is
    freed and automatically offered to the longest-waiting person on the waitlist
    (FIFO promotion). Returns (cancelled_booking, promoted_booking_or_None).
    """
    booking = (
        db.query(models.Booking)
        .filter(models.Booking.id == booking_id, models.Booking.user_id == user_id)
        .first()
    )
    if booking is None:
        raise ValueError("Booking not found")
    if booking.status == BookingStatus.CANCELLED:
        raise ValueError("Booking is already cancelled")

    was_active_seat = booking.status == BookingStatus.BOOKED
    booking.status = BookingStatus.CANCELLED
    booking.waitlist_position = None

    promoted: Optional[models.Booking] = None

    if was_active_seat:
        db.execute(
            update(models.Slot)
            .where(models.Slot.id == booking.slot_id)
            .values(booked_count=models.Slot.booked_count - 1)
        )
        db.commit()

        next_in_line = (
            db.query(models.Booking)
            .filter(
                models.Booking.slot_id == booking.slot_id,
                models.Booking.status == BookingStatus.WAITLISTED,
            )
            .order_by(models.Booking.waitlist_position.asc(), models.Booking.created_at.asc())
            .first()
        )
        if next_in_line:
            result = db.execute(
                update(models.Slot)
                .where(models.Slot.id == booking.slot_id, models.Slot.booked_count < models.Slot.capacity)
                .values(booked_count=models.Slot.booked_count + 1)
            )
            if result.rowcount == 1:
                next_in_line.status = BookingStatus.BOOKED
                next_in_line.waitlist_position = None
                promoted = next_in_line
                db.commit()
                db.refresh(promoted)

                # Shift everyone else on the waitlist up by one position
                remaining_waitlist = (
                    db.query(models.Booking)
                    .filter(
                        models.Booking.slot_id == booking.slot_id,
                        models.Booking.status == BookingStatus.WAITLISTED,
                    )
                    .order_by(models.Booking.waitlist_position.asc())
                    .all()
                )
                for idx, wl_booking in enumerate(remaining_waitlist, start=1):
                    wl_booking.waitlist_position = idx
                db.commit()
    else:
        db.commit()

    db.refresh(booking)
    return booking, promoted


def get_user_bookings(db: Session, user_id: int):
    return (
        db.query(models.Booking)
        .filter(models.Booking.user_id == user_id)
        .order_by(models.Booking.created_at.desc())
        .all()
    )
