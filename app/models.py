"""Pydantic API schemas for WarmWindow 2.0."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

SeatType = Literal["standard", "accessible", "companion"]
BookedBy = Literal["self", "caregiver"]
ReservationStatus = Literal[
    "confirmed",
    "waiting",
    "checked_in",
    "completed",
    "cancelled",
    "expired",
    "no_show",
]
VenueMode = Literal["normal", "winter_watch", "cold_wave"]


class CreateReservationRequest(BaseModel):
    venue_id: str = Field(min_length=2, max_length=64)
    earliest_arrival: str = Field(pattern=r"^\d{2}:\d{2}$")
    preferred_slot: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    seat_type: SeatType = "standard"
    with_companion: bool = False
    travel_buffer_minutes: int = Field(default=10, ge=0, le=60)
    booked_by: BookedBy = "self"
    idempotency_key: Optional[str] = Field(default=None, min_length=4, max_length=64)


class LookupReservationRequest(BaseModel):
    ref: str = Field(min_length=4, max_length=24)
    manage_key: Optional[str] = Field(default=None, max_length=64)
    visitor_token: Optional[str] = Field(default=None, max_length=512)
    date_ist: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class CancelReservationRequest(BaseModel):
    venue_id: str = Field(min_length=2, max_length=64)
    ref: str = Field(min_length=4, max_length=24)
    manage_key: Optional[str] = Field(default=None, max_length=64)
    visitor_token: Optional[str] = Field(default=None, max_length=512)
    date_ist: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class RescheduleReservationRequest(BaseModel):
    venue_id: str = Field(min_length=2, max_length=64)
    ref: str = Field(min_length=4, max_length=24)
    new_earliest_arrival: str = Field(pattern=r"^\d{2}:\d{2}$")
    manage_key: Optional[str] = Field(default=None, max_length=64)
    visitor_token: Optional[str] = Field(default=None, max_length=512)
    date_ist: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class CheckInRequest(BaseModel):
    venue_id: str = Field(min_length=2, max_length=64)
    ref: str = Field(min_length=4, max_length=24)
    manage_key: Optional[str] = Field(default=None, max_length=64)
    visitor_token: Optional[str] = Field(default=None, max_length=512)
    date_ist: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class CoordinatorLoginRequest(BaseModel):
    mode: Literal["demo_session", "passcode"] = "demo_session"
    passcode: Optional[str] = Field(default=None, max_length=128)


class CoordinatorStatusActionRequest(BaseModel):
    venue_id: str = Field(min_length=2, max_length=64)
    ref: str = Field(min_length=4, max_length=24)
    action: Literal["check_in", "complete", "cancel", "no_show", "expire"]


class CoordinatorSlotUpdateRequest(BaseModel):
    venue_id: str = Field(min_length=2, max_length=64)
    slot_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    standard_total: Optional[int] = Field(default=None, ge=0, le=50)
    accessible_total: Optional[int] = Field(default=None, ge=0, le=20)
    companion_total: Optional[int] = Field(default=None, ge=0, le=20)
    unavailable_standard: Optional[int] = Field(default=None, ge=0, le=50)
    unavailable_accessible: Optional[int] = Field(default=None, ge=0, le=20)
    unavailable_companion: Optional[int] = Field(default=None, ge=0, le=20)


class CoordinatorVenueUpdateRequest(BaseModel):
    venue_id: str = Field(min_length=2, max_length=64)
    winter_mode: Optional[VenueMode] = None
    arrival_instructions: Optional[str] = Field(default=None, min_length=4, max_length=400)
    grace_period_minutes: Optional[int] = Field(default=None, ge=5, le=60)
    travel_buffer_default: Optional[int] = Field(default=None, ge=0, le=45)
    is_open: Optional[bool] = None
    closed_reason: Optional[str] = Field(default=None, max_length=200)


class CoordinatorHoursRequest(BaseModel):
    venue_id: str = Field(min_length=2, max_length=64)
    start_hour: int = Field(ge=6, le=12)
    end_hour: int = Field(ge=9, le=18)


class ConcurrencyLabRequest(BaseModel):
    venue_id: str = Field(default="pune-pension", min_length=2, max_length=64)
    slot_time: str = Field(default="10:15", pattern=r"^\d{2}:\d{2}$")
    seat_type: Literal["accessible", "standard"] = "accessible"
    request_count: int = Field(default=6, ge=2, le=10)
    prepare_single_seat: bool = True


class ResetSessionRequest(BaseModel):
    venue_id: Optional[str] = Field(default=None, max_length=64)
    scenario: Literal["default", "last_accessible", "waitlist_promotion"] = "last_accessible"


class RecommendRequest(BaseModel):
    venue_id: str = Field(min_length=2, max_length=64)
    earliest_arrival: str = Field(pattern=r"^\d{2}:\d{2}$")
    preferred_slot: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    seat_type: SeatType = "standard"
    with_companion: bool = False
    travel_buffer_minutes: int = Field(default=10, ge=0, le=60)
