from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field

from .models import BookingStatus


# ---------- Auth ----------

class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class UserOut(BaseModel):
    id: int
    username: str
    email: EmailStr
    is_admin: bool

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class LoginRequest(BaseModel):
    username: str
    password: str


# ---------- Slots ----------

class SlotCreate(BaseModel):
    label: str = Field(min_length=1, max_length=128)
    start_time: datetime
    end_time: datetime
    capacity: int = Field(default=10, ge=1, le=500)


class SlotOut(BaseModel):
    id: int
    label: str
    start_time: datetime
    end_time: datetime
    capacity: int
    booked_count: int
    remaining: int
    is_full: bool

    class Config:
        from_attributes = True


# ---------- Bookings ----------

class BookingOut(BaseModel):
    id: int
    slot_id: int
    user_id: int
    status: BookingStatus
    waitlist_position: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True


class BookingResult(BaseModel):
    booking: BookingOut
    message: str
