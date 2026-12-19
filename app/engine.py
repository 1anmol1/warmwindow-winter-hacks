"""Deterministic, accessibility-first indoor waiting allocation engine.

Zero personal or medical information is collected. All demonstration venues are fictional.
"""
from __future__ import annotations

import copy
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from .auth import generate_manage_key, generate_reference, hash_secret

IST = timezone(timedelta(hours=5, minutes=30))

# Explicit reservation state machine transitions
VALID_TRANSITIONS: Dict[str, set[str]] = {
    "confirmed": {"checked_in", "cancelled", "expired", "no_show"},
    "waiting": {"confirmed", "cancelled", "expired"},
    "checked_in": {"completed", "cancelled"},
    "completed": set(),
    "cancelled": set(),
    "expired": set(),
    "no_show": set(),
}

ACTIVE_OCCUPYING_STATUSES = {"confirmed", "checked_in"}
MAX_BOOKINGS_PER_SESSION_VENUE = 150
MAX_EVENTS_LOGGED = 40
MAX_IDEMPOTENCY_KEYS = 60

# Fictional Indian winter demonstration venues (coarse city coordinates only for Open-Meteo)
VENUE_CATALOG: List[Dict[str, Any]] = [
    {
        "id": "pune-pension",
        "name": "Shivajinagar Pension & Seva Kendra",
        "short_name": "Shivajinagar Kendra",
        "category": "Pension & Senior Service Office",
        "city": "Pune",
        "state": "Maharashtra",
        "lat": 18.53,
        "lon": 73.85,
        "timezone": "Asia/Kolkata",
        "indoor_seating_note": "Heated ground-floor hall · step-free ramp entrance · 2 chairs reserved near doorway for mobility aids.",
        "arrival_instructions": "Enter via the covered East Ramp. Show your anonymous WW- reference at Desk B inside the warm lobby up to 10 minutes before your window.",
        "default_standard": 3,
        "default_accessible": 1,
        "default_companion": 1,
        "default_winter_mode": "winter_watch",
        "default_slots": ["09:00", "09:15", "09:30", "09:45", "10:00", "10:15", "10:30", "10:45", "11:00", "11:15"],
        "is_demo": True,
    },
    {
        "id": "delhi-community",
        "name": "Lajpat Nagar Community Assistance Hall",
        "short_name": "Lajpat Nagar Hall",
        "category": "Community Centre",
        "city": "New Delhi",
        "state": "Delhi",
        "lat": 28.57,
        "lon": 77.24,
        "timezone": "Asia/Kolkata",
        "indoor_seating_note": "Enclosed south hall with wind curtain, drinking water, and wider aisle spacing for wheelchairs and walkers.",
        "arrival_instructions": "Wait inside the foyer once checked in. Please arrive during your confirmed 15-minute window rather than before opening.",
        "default_standard": 4,
        "default_accessible": 2,
        "default_companion": 2,
        "default_winter_mode": "cold_wave",
        "default_slots": ["09:00", "09:15", "09:30", "09:45", "10:00", "10:15", "10:30", "10:45", "11:00", "11:15"],
        "is_demo": True,
    },
    {
        "id": "lucknow-municipal",
        "name": "Gomti Nagar Municipal Service Room",
        "short_name": "Gomti Nagar Municipal",
        "category": "Municipal Office",
        "city": "Lucknow",
        "state": "Uttar Pradesh",
        "lat": 26.85,
        "lon": 80.99,
        "timezone": "Asia/Kolkata",
        "indoor_seating_note": "Ground-floor waiting room with cushioned benches, priority exit access, and caregiver seating beside accessible bays.",
        "arrival_instructions": "Use Gate 1 (covered walkway). Volunteers confirm references by code only — no ID document is scanned by WarmWindow.",
        "default_standard": 3,
        "default_accessible": 1,
        "default_companion": 1,
        "default_winter_mode": "winter_watch",
        "default_slots": ["09:00", "09:15", "09:30", "09:45", "10:00", "10:15", "10:30", "10:45", "11:00", "11:15"],
        "is_demo": True,
    },
    {
        "id": "amritsar-library",
        "name": "Hall Gate Public Library Waiting Annexe",
        "short_name": "Hall Gate Library",
        "category": "Public Library & Winter Event Venue",
        "city": "Amritsar",
        "state": "Punjab",
        "lat": 31.63,
        "lon": 74.87,
        "timezone": "Asia/Kolkata",
        "indoor_seating_note": "Quiet sunlit reading annexe serving as a warm indoor waiting room during morning fog advisories.",
        "arrival_instructions": "Enter through the main reading-room vestibule. Large-print signage marks accessible and companion seating.",
        "default_standard": 4,
        "default_accessible": 1,
        "default_companion": 1,
        "default_winter_mode": "cold_wave",
        "default_slots": ["09:00", "09:15", "09:30", "09:45", "10:00", "10:15", "10:30", "10:45", "11:00", "11:15"],
        "is_demo": True,
    },
]

VENUES_BY_ID: Dict[str, Dict[str, Any]] = {v["id"]: v for v in VENUE_CATALOG}


def today_ist() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d")


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_venue_meta(venue_id: str) -> Dict[str, Any]:
    meta = VENUES_BY_ID.get(venue_id)
    if not meta:
        raise ValueError(f"Unknown venue: {venue_id}")
    return meta


def generate_slots(start_hour: int, end_hour: int) -> List[str]:
    if not (6 <= start_hour < end_hour <= 18):
        raise ValueError("Operating hours must be between 06:00 and 18:00, with end after start.")
    slots: List[str] = []
    hour, minute = start_hour, 0
    while hour < end_hour:
        slots.append(f"{hour:02d}:{minute:02d}")
        minute += 15
        if minute == 60:
            minute = 0
            hour += 1
    return slots


def _log_event(
    state: Dict[str, Any],
    event_type: str,
    message: str,
    actor: str = "system",
    ref: Optional[str] = None,
) -> None:
    entry: Dict[str, Any] = {
        "at": now_utc_iso(),
        "type": event_type,
        "actor": actor,
        "message": message,
    }
    if ref:
        entry["ref"] = ref
    state["events"] = ([entry] + state.get("events", []))[:MAX_EVENTS_LOGGED]


def _make_slot(
    time_str: str,
    standard_total: int,
    accessible_total: int,
    companion_total: int,
) -> Dict[str, Any]:
    return {
        "time": time_str,
        "standard_total": standard_total,
        "accessible_total": accessible_total,
        "companion_total": companion_total,
        "unavailable_standard": 0,
        "unavailable_accessible": 0,
        "unavailable_companion": 0,
    }


def fresh_state(venue_id: str = "pune-pension") -> Dict[str, Any]:
    meta = get_venue_meta(venue_id)
    return {
        "venue_id": venue_id,
        "date_ist": today_ist(),
        "is_open": True,
        "closed_reason": "",
        "winter_mode": meta["default_winter_mode"],
        "arrival_instructions": meta["arrival_instructions"],
        "grace_period_minutes": 15,
        "travel_buffer_default": 10,
        "slots": [
            _make_slot(
                t,
                meta["default_standard"],
                meta["default_accessible"],
                meta["default_companion"],
            )
            for t in meta["default_slots"]
        ],
        "bookings": [],
        "events": [],
        "idempotency": {},
        "stats": {
            "total_created": 0,
            "total_promoted": 0,
            "total_cancelled": 0,
            "total_completed": 0,
            "total_expired": 0,
            "total_no_show": 0,
            "total_conflicts_handled": 0,
            "total_waitlisted": 0,
        },
        "seq": 0,
    }


def slot_occupancy(state: Dict[str, Any], slot_time: str) -> Dict[str, int]:
    """Count currently occupied/confirmed seats by protected category in a slot."""
    std = acc = comp = 0
    for b in state["bookings"]:
        if b["status"] in ACTIVE_OCCUPYING_STATUSES and b["slot"] == slot_time:
            st = b["seat_type"]
            if st == "standard":
                std += 1
            elif st == "accessible":
                acc += 1
                if b.get("with_companion"):
                    comp += 1
            elif st == "companion":
                comp += 1
    return {"standard": std, "accessible": acc, "companion": comp}


def slot_remaining(state: Dict[str, Any], slot: Dict[str, Any]) -> Dict[str, int]:
    used = slot_occupancy(state, slot["time"])
    return {
        "standard": max(0, slot["standard_total"] - slot.get("unavailable_standard", 0) - used["standard"]),
        "accessible": max(0, slot["accessible_total"] - slot.get("unavailable_accessible", 0) - used["accessible"]),
        "companion": max(0, slot["companion_total"] - slot.get("unavailable_companion", 0) - used["companion"]),
    }


def can_fit(
    state: Dict[str, Any],
    slot: Dict[str, Any],
    seat_type: str,
    with_companion: bool = False,
) -> bool:
    rem = slot_remaining(state, slot)
    if seat_type == "standard":
        return rem["standard"] >= 1
    if seat_type == "accessible":
        if with_companion:
            return rem["accessible"] >= 1 and rem["companion"] >= 1
        return rem["accessible"] >= 1
    if seat_type == "companion":
        return rem["companion"] >= 1
    return False


def _minutes(time_str: str) -> int:
    h, m = time_str.split(":")
    return int(h) * 60 + int(m)


def _window_pressure(state: Dict[str, Any], slot: Dict[str, Any]) -> float:
    total = slot["standard_total"] + slot["accessible_total"] + slot["companion_total"]
    if total <= 0:
        return 1.0
    used = slot_occupancy(state, slot["time"])
    occ = used["standard"] + used["accessible"] + used["companion"]
    wait_count = sum(
        1 for b in state["bookings"] if b["status"] == "waiting" and b["earliest_arrival"] <= slot["time"]
    )
    return min(1.0, (occ / total) + 0.08 * wait_count)


def recommend_windows(
    state: Dict[str, Any],
    earliest_arrival: str,
    seat_type: str = "standard",
    with_companion: bool = False,
    preferred_slot: Optional[str] = None,
    travel_buffer_minutes: int = 10,
    weather: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Explainable cold-exposure-aware arrival window recommendation engine."""
    valid_times = [sl["time"] for sl in state["slots"]]
    if earliest_arrival not in valid_times:
        raise ValueError(f"Choose a valid arrival window ({valid_times[0]}–{valid_times[-1]}).")
    if seat_type not in ("standard", "accessible", "companion"):
        raise ValueError("Seat type must be standard, accessible, or companion.")
    if with_companion and seat_type != "accessible":
        with_companion = False

    if not state.get("is_open", True):
        return {
            "recommended_slot": None,
            "explanation": f"This venue is currently paused ({state.get('closed_reason') or 'temporary closure'}). No indoor windows can be recommended.",
            "candidates": [],
            "factors": {
                "winter_mode": state.get("winter_mode", "normal"),
                "weather_source": weather.get("source") if weather else "Not loaded",
                "travel_buffer_minutes": travel_buffer_minutes,
            },
        }

    is_winter_elevated = state.get("winter_mode") in ("winter_watch", "cold_wave")
    is_chilly_weather = bool(weather and weather.get("available") and weather.get("is_chilly"))
    effective_buffer = travel_buffer_minutes + (5 if state.get("winter_mode") == "cold_wave" else 0)
    earliest_min = _minutes(earliest_arrival)
    preferred_min = _minutes(preferred_slot) if preferred_slot and preferred_slot in valid_times else None

    candidates: List[Dict[str, Any]] = []
    for slot in state["slots"]:
        slot_min = _minutes(slot["time"])
        if slot_min < earliest_min:
            continue
        rem = slot_remaining(state, slot)
        compatible = can_fit(state, slot, seat_type, with_companion)
        pressure = _window_pressure(state, slot)
        delay_min = slot_min - earliest_min

        # Scoring: lower score is better
        score = delay_min * 0.6
        if not compatible:
            score += 500
        # Reward calmer indoor windows when winter mode or chilly weather is active
        comfort_weight = 42 if (is_winter_elevated or is_chilly_weather) else 18
        score += pressure * comfort_weight
        if preferred_min is not None:
            score += abs(slot_min - preferred_min) * 0.35

        # Plain-language tag
        if not compatible:
            label = "Full (waitlist eligible)"
        elif pressure <= 0.45:
            label = "Calm & spacious"
        elif pressure <= 0.75:
            label = "Moderate indoor load"
        else:
            label = "Nearly full"

        candidates.append({
            "time": slot["time"],
            "compatible": compatible,
            "remaining": rem,
            "pressure": round(pressure, 2),
            "delay_minutes": delay_min,
            "label": label,
            "score": round(score, 2),
            "leave_by_note": (
                f"Allow ~{effective_buffer} min travel buffer"
                if delay_min >= effective_buffer
                else f"Immediate travel (~{effective_buffer} min buffer advised)"
            ),
        })

    compatible_list = [c for c in candidates if c["compatible"]]
    if compatible_list:
        best = min(compatible_list, key=lambda c: c["score"])
        seat_label = (
            "accessible + companion seat pair"
            if (seat_type == "accessible" and with_companion)
            else f"{seat_type} seat"
        )
        reasons = [
            f"{best['time']} IST is recommended because a compatible {seat_label} is available"
        ]
        if best["delay_minutes"] == 0:
            reasons.append("it matches your earliest arrival")
        else:
            reasons.append(f"it is {best['delay_minutes']} min after your earliest arrival while avoiding earlier crowding")
        if best["pressure"] <= 0.5:
            reasons.append("indoor occupancy is lower than nearby windows")
        if state.get("winter_mode") == "cold_wave":
            reasons.append("Cold Wave mode adds a 5-min arrival buffer")
        if is_chilly_weather and weather and weather.get("apparent_temperature_c") is not None:
            reasons.append(
                f"Open-Meteo reports feels-like {weather['apparent_temperature_c']}°C in {weather['city']}"
            )
        explanation = reasons[0] + ", " + ", ".join(reasons[1:]) + "."
        recommended_slot = best["time"]
    else:
        recommended_slot = None
        seat_label = (
            "accessible + companion pair"
            if (seat_type == "accessible" and with_companion)
            else f"{seat_type} seat"
        )
        explanation = (
            f"No {seat_label} is currently free from {earliest_arrival} IST onwards. "
            "You can join the waiting list and be promoted automatically if a compatible reservation is released or expires."
        )

    return {
        "recommended_slot": recommended_slot,
        "explanation": explanation,
        "candidates": candidates,
        "factors": {
            "winter_mode": state.get("winter_mode", "normal"),
            "effective_travel_buffer_minutes": effective_buffer,
            "weather_available": bool(weather and weather.get("available")),
            "weather_source": weather.get("source") if weather else "Unavailable",
            "weather_updated_at": weather.get("updated_at") if weather else None,
            "data_notice": "Indoor capacity is fictional demonstration data. Arrival windows are NOT guaranteed service-counter times.",
        },
    }


def _allocate_booking(state: Dict[str, Any], booking: Dict[str, Any], preferred_slot: Optional[str] = None) -> bool:
    """Assign the best compatible slot >= earliest_arrival. Never consumes protected accessible capacity for standard seats."""
    ordered_slots = [sl for sl in state["slots"] if sl["time"] >= booking["earliest_arrival"]]
    if preferred_slot:
        preferred_first = [sl for sl in ordered_slots if sl["time"] == preferred_slot]
        others = [sl for sl in ordered_slots if sl["time"] != preferred_slot]
        ordered_slots = preferred_first + others

    for slot in ordered_slots:
        if can_fit(state, slot, booking["seat_type"], booking.get("with_companion", False)):
            booking["status"] = "confirmed"
            booking["slot"] = slot["time"]
            booking["updated_at"] = now_utc_iso()
            return True

    booking["status"] = "waiting"
    booking["slot"] = None
    booking["updated_at"] = now_utc_iso()
    return False


def _promote_waitlist(state: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Reconsider waiting requests in fair FIFO order with compatibility checks.

    A blocked waiting request never blocks a later compatible request.
    Tracks `wait_skips` transparently to document fairness behaviour.
    """
    promoted: List[Dict[str, Any]] = []
    waiting_indices = [i for i, b in enumerate(state["bookings"]) if b["status"] == "waiting"]
    if not waiting_indices:
        return promoted

    skipped_so_far: List[Dict[str, Any]] = []
    for idx in waiting_indices:
        b = state["bookings"][idx]
        if _allocate_booking(state, b):
            b["promoted_at"] = now_utc_iso()
            b["waitlist_position_at_promotion"] = len(skipped_so_far) + 1
            state["stats"]["total_promoted"] = state["stats"].get("total_promoted", 0) + 1
            promoted.append(b)
            _log_event(
                state,
                "promoted",
                f"{b['ref']} promoted from waitlist to {b['slot']} IST ({b['seat_type']}{' + companion' if b.get('with_companion') else ''})",
                actor="system",
                ref=b["ref"],
            )
            for skipped in skipped_so_far:
                skipped["wait_skips"] = skipped.get("wait_skips", 0) + 1
        else:
            skipped_so_far.append(b)
    return promoted


def _find_booking(state: Dict[str, Any], ref: str) -> Dict[str, Any]:
    ref_norm = (ref or "").strip().upper()
    booking = next((b for b in state["bookings"] if b["ref"] == ref_norm), None)
    if not booking:
        raise ValueError(f"Reservation {ref_norm or '(empty)'} not found.")
    return booking


def _assert_transition(booking: Dict[str, Any], target_status: str) -> None:
    current = booking["status"]
    if target_status not in VALID_TRANSITIONS.get(current, set()):
        raise ValueError(f"Cannot change reservation from '{current}' to '{target_status}'.")


def public_booking(booking: Dict[str, Any]) -> Dict[str, Any]:
    """Strip internal secret hash before returning booking to clients."""
    return {k: v for k, v in booking.items() if k != "manage_key_hash"}


def reserve(
    state: Dict[str, Any],
    earliest_arrival: str,
    seat_type: str = "standard",
    with_companion: bool = False,
    preferred_slot: Optional[str] = None,
    travel_buffer_minutes: int = 10,
    booked_by: str = "self",
    idempotency_key: Optional[str] = None,
    actor: str = "visitor",
) -> Tuple[Dict[str, Any], Optional[str], bool]:
    """Create a reservation atomically inside the caller's CAS transaction.

    Returns (booking_dict, raw_manage_key_or_None_if_idempotent_replay, was_replayed).
    """
    if not state.get("is_open", True):
        raise ValueError("Venue indoor waiting reservations are currently paused.")

    valid_times = {sl["time"] for sl in state["slots"]}
    if earliest_arrival not in valid_times:
        raise ValueError("Choose a valid arrival window inside operating hours.")
    if preferred_slot and preferred_slot not in valid_times:
        raise ValueError("Preferred arrival window is outside operating hours.")
    if seat_type not in ("standard", "accessible", "companion"):
        raise ValueError("Choose standard, accessible, or companion seating.")
    if with_companion and seat_type != "accessible":
        raise ValueError("Companion pairing is available with accessible seat reservations.")
    if booked_by not in ("self", "caregiver"):
        raise ValueError("booked_by must be self or caregiver.")
    if len(state["bookings"]) >= MAX_BOOKINGS_PER_SESSION_VENUE:
        raise ValueError("Demo workspace limit reached. Please reset your isolated demo session.")

    # Idempotency check prevents accidental duplicate bookings on retry/double-click
    idem_map: Dict[str, str] = state.setdefault("idempotency", {})
    if idempotency_key and idempotency_key in idem_map:
        existing_ref = idem_map[idempotency_key]
        existing = next((b for b in state["bookings"] if b["ref"] == existing_ref), None)
        if existing:
            return existing, None, True

    state["seq"] += 1
    ref = generate_reference()
    while any(b["ref"] == ref for b in state["bookings"]):
        ref = generate_reference()
    manage_key = generate_manage_key()
    now = now_utc_iso()

    booking: Dict[str, Any] = {
        "ref": ref,
        "seq": state["seq"],
        "manage_key_hash": hash_secret(manage_key),
        "earliest_arrival": earliest_arrival,
        "preferred_slot": preferred_slot,
        "seat_type": seat_type,
        "with_companion": bool(with_companion),
        "travel_buffer_minutes": int(travel_buffer_minutes),
        "booked_by": booked_by,
        "status": "waiting",
        "slot": None,
        "wait_skips": 0,
        "created_at": now,
        "updated_at": now,
    }

    allocated = _allocate_booking(state, booking, preferred_slot=preferred_slot)
    state["bookings"].append(booking)
    state["stats"]["total_created"] = state["stats"].get("total_created", 0) + 1
    if not allocated:
        state["stats"]["total_waitlisted"] = state["stats"].get("total_waitlisted", 0) + 1

    if idempotency_key:
        idem_map[idempotency_key] = ref
        if len(idem_map) > MAX_IDEMPOTENCY_KEYS:
            oldest_key = next(iter(idem_map))
            del idem_map[oldest_key]

    seat_desc = f"{seat_type}{' + companion' if with_companion else ''}"
    actor_desc = "caregiver-assisted" if booked_by == "caregiver" else actor
    if allocated:
        _log_event(
            state,
            "reserved",
            f"{ref} confirmed for {booking['slot']} IST ({seat_desc}, {actor_desc})",
            actor=actor,
            ref=ref,
        )
    else:
        _log_event(
            state,
            "waitlisted",
            f"{ref} added to waitlist from {earliest_arrival} IST ({seat_desc}, {actor_desc})",
            actor=actor,
            ref=ref,
        )

    return booking, manage_key, False


def transition_status(
    state: Dict[str, Any],
    ref: str,
    target_status: str,
    actor: str = "coordinator",
    idempotent_cancel: bool = False,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Apply a validated state machine transition and auto-promote waitlist on release."""
    booking = _find_booking(state, ref)
    if idempotent_cancel and target_status == "cancelled" and booking["status"] == "cancelled":
        return booking, []

    was_occupying = booking["status"] in ACTIVE_OCCUPYING_STATUSES
    prev_slot = booking.get("slot")
    _assert_transition(booking, target_status)

    booking["status"] = target_status
    booking["updated_at"] = now_utc_iso()
    if target_status == "checked_in":
        booking["checked_in_at"] = booking["updated_at"]
    elif target_status == "completed":
        booking["completed_at"] = booking["updated_at"]
        booking["slot"] = prev_slot  # Keep historical slot for analytics/display
        state["stats"]["total_completed"] = state["stats"].get("total_completed", 0) + 1
    elif target_status == "cancelled":
        booking["released_from_slot"] = prev_slot
        booking["slot"] = None
        state["stats"]["total_cancelled"] = state["stats"].get("total_cancelled", 0) + 1
    elif target_status == "expired":
        booking["released_from_slot"] = prev_slot
        booking["slot"] = None
        state["stats"]["total_expired"] = state["stats"].get("total_expired", 0) + 1
    elif target_status == "no_show":
        booking["released_from_slot"] = prev_slot
        booking["slot"] = None
        state["stats"]["total_no_show"] = state["stats"].get("total_no_show", 0) + 1

    action_word = {
        "checked_in": "checked in indoors",
        "completed": "visit completed (seat freed)",
        "cancelled": "cancelled and released",
        "expired": "marked expired (seat freed)",
        "no_show": "marked no-show (seat freed)",
    }.get(target_status, target_status)
    _log_event(state, target_status, f"{booking['ref']} {action_word}", actor=actor, ref=booking["ref"])

    promoted: List[Dict[str, Any]] = []
    if was_occupying and target_status in ("cancelled", "completed", "expired", "no_show"):
        promoted = _promote_waitlist(state)
    return booking, promoted


def reschedule(
    state: Dict[str, Any],
    ref: str,
    new_earliest: str,
    actor: str = "visitor",
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Reschedule an active reservation, releasing its old slot and promoting eligible waiting requests."""
    valid_times = {sl["time"] for sl in state["slots"]}
    if new_earliest not in valid_times:
        raise ValueError("Choose a valid new arrival window.")
    booking = _find_booking(state, ref)
    if booking["status"] not in ("confirmed", "waiting"):
        raise ValueError("Only confirmed or waiting reservations can be rescheduled.")

    old_slot = booking.get("slot")
    old_status = booking["status"]
    booking["earliest_arrival"] = new_earliest
    booking["preferred_slot"] = new_earliest
    booking["slot"] = None
    booking["status"] = "waiting"

    allocated = _allocate_booking(state, booking, preferred_slot=new_earliest)
    outcome = f"moved to {booking['slot']} IST" if allocated else "placed on waitlist for new window"
    _log_event(
        state,
        "rescheduled",
        f"{booking['ref']} rescheduled from {old_slot or 'waitlist'} to earliest {new_earliest} IST ({outcome})",
        actor=actor,
        ref=booking["ref"],
    )

    promoted: List[Dict[str, Any]] = []
    if old_status == "confirmed" and old_slot and booking.get("slot") != old_slot:
        promoted = _promote_waitlist(state)
    return booking, promoted


def update_slot_capacity(
    state: Dict[str, Any],
    slot_time: str,
    standard_total: Optional[int] = None,
    accessible_total: Optional[int] = None,
    companion_total: Optional[int] = None,
    unavailable_standard: Optional[int] = None,
    unavailable_accessible: Optional[int] = None,
    unavailable_companion: Optional[int] = None,
) -> Dict[str, Any]:
    slot = next((sl for sl in state["slots"] if sl["time"] == slot_time), None)
    if not slot:
        raise ValueError(f"Window {slot_time} not found.")

    used = slot_occupancy(state, slot_time)
    if standard_total is not None:
        if standard_total < used["standard"]:
            raise ValueError(f"Cannot reduce standard seats below {used['standard']} currently confirmed.")
        slot["standard_total"] = standard_total
    if accessible_total is not None:
        if accessible_total < used["accessible"]:
            raise ValueError(f"Cannot reduce accessible seats below {used['accessible']} currently confirmed.")
        slot["accessible_total"] = accessible_total
    if companion_total is not None:
        if companion_total < used["companion"]:
            raise ValueError(f"Cannot reduce companion seats below {used['companion']} currently confirmed.")
        slot["companion_total"] = companion_total

    if unavailable_standard is not None:
        if slot["standard_total"] - unavailable_standard < used["standard"]:
            raise ValueError("Unavailable hold would displace already confirmed standard reservations.")
        slot["unavailable_standard"] = unavailable_standard
    if unavailable_accessible is not None:
        if slot["accessible_total"] - unavailable_accessible < used["accessible"]:
            raise ValueError("Unavailable hold would displace already confirmed accessible reservations.")
        slot["unavailable_accessible"] = unavailable_accessible
    if unavailable_companion is not None:
        if slot["companion_total"] - unavailable_companion < used["companion"]:
            raise ValueError("Unavailable hold would displace already confirmed companion reservations.")
        slot["unavailable_companion"] = unavailable_companion

    _log_event(
        state,
        "capacity_updated",
        f"Coordinator updated {slot_time} IST capacity (std {slot['standard_total'] - slot['unavailable_standard']}, acc {slot['accessible_total'] - slot['unavailable_accessible']}, comp {slot['companion_total'] - slot['unavailable_companion']})",
        actor="coordinator",
    )
    _promote_waitlist(state)
    return slot


def update_venue_settings(
    state: Dict[str, Any],
    winter_mode: Optional[str] = None,
    arrival_instructions: Optional[str] = None,
    grace_period_minutes: Optional[int] = None,
    travel_buffer_default: Optional[int] = None,
    is_open: Optional[bool] = None,
    closed_reason: Optional[str] = None,
) -> None:
    changes: List[str] = []
    if winter_mode is not None:
        if winter_mode not in ("normal", "winter_watch", "cold_wave"):
            raise ValueError("Invalid winter mode.")
        state["winter_mode"] = winter_mode
        changes.append(f"winter mode → {winter_mode.replace('_', ' ')}")
    if arrival_instructions is not None:
        state["arrival_instructions"] = arrival_instructions.strip()
        changes.append("arrival instructions updated")
    if grace_period_minutes is not None:
        state["grace_period_minutes"] = grace_period_minutes
        changes.append(f"grace period → {grace_period_minutes} min")
    if travel_buffer_default is not None:
        state["travel_buffer_default"] = travel_buffer_default
        changes.append(f"travel buffer → {travel_buffer_default} min")
    if is_open is not None:
        state["is_open"] = is_open
        state["closed_reason"] = (closed_reason or "").strip() if not is_open else ""
        changes.append("venue opened" if is_open else f"venue paused ({state['closed_reason'] or 'coordinator hold'})")
    if changes:
        _log_event(state, "settings_updated", "Coordinator: " + "; ".join(changes), actor="coordinator")


def update_operating_hours(state: Dict[str, Any], start_hour: int, end_hour: int) -> None:
    new_times = generate_slots(start_hour, end_hour)
    for b in state["bookings"]:
        if b["status"] in ACTIVE_OCCUPYING_STATUSES and b["slot"] not in new_times:
            raise ValueError(f"Cannot shrink hours while {b['ref']} is confirmed at {b['slot']} IST.")
    existing = {sl["time"]: sl for sl in state["slots"]}
    meta = get_venue_meta(state["venue_id"])
    state["slots"] = [
        existing.get(
            t,
            _make_slot(t, meta["default_standard"], meta["default_accessible"], meta["default_companion"]),
        )
        for t in new_times
    ]
    _log_event(
        state,
        "hours_updated",
        f"Operating windows set to {new_times[0]}–{new_times[-1]} IST",
        actor="coordinator",
    )


def prepare_single_seat_scenario(
    state: Dict[str, Any],
    slot_time: str = "10:15",
    seat_type: str = "accessible",
) -> None:
    """Ensure exactly 1 compatible seat remains open across [slot_time..end] for the live race lab.

    Only the single seat in `slot_time` stays open, so concurrent requests for that
    window genuinely produce 1 winner and N-1 waitlisted visitors (never spilling to later slots).
    """
    slot = next((sl for sl in state["slots"] if sl["time"] == slot_time), None)
    if not slot:
        raise ValueError(f"Window {slot_time} not found.")

    # Cancel stale active bookings in this target seat category for this slot and
    # stale waiting entries from prior Race Lab runs so waitlist counts stay exact.
    for b in state["bookings"]:
        is_target_occupied = (
            b["status"] in ACTIVE_OCCUPYING_STATUSES
            and b["slot"] == slot_time
            and b["seat_type"] == seat_type
        )
        is_stale_race_waiter = (
            b["status"] == "waiting"
            and b["seat_type"] == seat_type
            and b.get("earliest_arrival") == slot_time
        )
        if is_target_occupied or is_stale_race_waiter:
            b["status"] = "cancelled"
            b["released_from_slot"] = slot_time if is_target_occupied else None
            b["slot"] = None
            b["updated_at"] = now_utc_iso()

    total_key = f"{seat_type}_total"
    unavail_key = f"unavailable_{seat_type}"
    slot[total_key] = max(1, slot[total_key])
    slot[unavail_key] = max(0, slot[total_key] - 1)

    # Close remaining capacity in later slots for this seat category (without displacing
    # any already-confirmed bookings) so extra requests enter the waiting list.
    for sl in state["slots"]:
        if sl["time"] > slot_time:
            used = slot_occupancy(state, sl["time"])[seat_type]
            sl[unavail_key] = max(0, sl[total_key] - used)

    _log_event(
        state,
        "lab_prepared",
        f"Concurrency lab armed: only 1 {seat_type} seat open at {slot_time} IST (later windows full)",
        actor="system",
    )


def compute_analytics(state: Dict[str, Any]) -> Dict[str, Any]:
    """Derive honest real-time analytics strictly from recorded application state.

    Sums per-slot remaining and occupancy directly so headline cards always
    match the exact numbers shown in the per-slot capacity bars.
    """
    total_standard = sum(max(0, sl["standard_total"] - sl.get("unavailable_standard", 0)) for sl in state["slots"])
    total_accessible = sum(max(0, sl["accessible_total"] - sl.get("unavailable_accessible", 0)) for sl in state["slots"])
    total_companion = sum(max(0, sl["companion_total"] - sl.get("unavailable_companion", 0)) for sl in state["slots"])
    total_cap = total_standard + total_accessible + total_companion

    used_std = used_acc = used_comp = 0
    free_std = free_acc = free_comp = 0
    for sl in state["slots"]:
        occ = slot_occupancy(state, sl["time"])
        rem = slot_remaining(state, sl)
        used_std += occ["standard"]
        used_acc += occ["accessible"]
        used_comp += occ["companion"]
        free_std += rem["standard"]
        free_acc += rem["accessible"]
        free_comp += rem["companion"]
    total_used = used_std + used_acc + used_comp
    total_free = free_std + free_acc + free_comp

    waiting_count = sum(1 for b in state["bookings"] if b["status"] == "waiting")
    checked_in_count = sum(1 for b in state["bookings"] if b["status"] == "checked_in")
    confirmed_count = sum(1 for b in state["bookings"] if b["status"] == "confirmed")
    caregiver_count = sum(1 for b in state["bookings"] if b.get("booked_by") == "caregiver")

    stats = state.get("stats", {})
    return {
        "capacity": {
            "total": total_cap,
            "occupied": total_used,
            "available": total_free,
            "utilization_pct": round((100.0 * total_used / total_cap), 1) if total_cap else 0.0,
            "standard_free": free_std,
            "standard_total": total_standard,
            "accessible_free": free_acc,
            "accessible_total": total_accessible,
            "companion_free": free_comp,
            "companion_total": total_companion,
        },
        "queue": {
            "confirmed": confirmed_count,
            "checked_in": checked_in_count,
            "waiting": waiting_count,
            "caregiver_assisted": caregiver_count,
        },
        "lifecycle": {
            "total_created": stats.get("total_created", 0),
            "total_promoted": stats.get("total_promoted", 0),
            "total_cancelled": stats.get("total_cancelled", 0),
            "total_completed": stats.get("total_completed", 0),
            "total_expired": stats.get("total_expired", 0),
            "total_no_show": stats.get("total_no_show", 0),
            "total_waitlisted": stats.get("total_waitlisted", 0),
            "conflicts_handled": stats.get("total_conflicts_handled", 0),
        },
        "data_notice": "Calculated strictly from recorded events in this session — fictional demonstration data.",
    }


def serialize_state_view(state: Dict[str, Any]) -> Dict[str, Any]:
    """Return a clean client-safe snapshot with per-slot availability and analytics."""
    meta = get_venue_meta(state["venue_id"])
    slots_view = []
    for sl in state["slots"]:
        occ = slot_occupancy(state, sl["time"])
        rem = slot_remaining(state, sl)
        wait_here = sum(1 for b in state["bookings"] if b["status"] == "waiting" and b["earliest_arrival"] == sl["time"])
        slots_view.append({
            **sl,
            "used": occ,
            "remaining": rem,
            "waiting_from_here": wait_here,
        })
    return {
        "venue": meta,
        "date_ist": state["date_ist"],
        "is_open": state.get("is_open", True),
        "closed_reason": state.get("closed_reason", ""),
        "winter_mode": state.get("winter_mode", "normal"),
        "arrival_instructions": state.get("arrival_instructions", meta["arrival_instructions"]),
        "grace_period_minutes": state.get("grace_period_minutes", 15),
        "travel_buffer_default": state.get("travel_buffer_default", 10),
        "slots": slots_view,
        "bookings": [public_booking(b) for b in reversed(state["bookings"])],
        "events": state.get("events", []),
        "analytics": compute_analytics(state),
        "fairness_policy": {
            "summary": "FIFO promotion within compatible seat categories. Standard bookings never take protected accessible seats. A blocked waiting request does not hold back a later compatible request.",
            "limitation": "No automated medical or vulnerability scoring is performed — WarmWindow intentionally avoids opaque AI triage.",
        },
    }


def seed_state(venue_id: str = "pune-pension", scenario: str = "last_accessible") -> Dict[str, Any]:
    """Load an honest, realistic fictional winter morning scenario."""
    s = fresh_state(venue_id)
    meta = get_venue_meta(venue_id)
    # Fill earliest two windows to show why staggering & recommendation matter
    for t in meta["default_slots"][:2]:
        for _ in range(meta["default_standard"]):
            reserve(s, t, "standard", actor="system")
        for _ in range(meta["default_accessible"]):
            reserve(s, t, "accessible", actor="system")
    # Fill 09:30 partially
    if len(meta["default_slots"]) > 2:
        reserve(s, meta["default_slots"][2], "standard", actor="system")
        reserve(s, meta["default_slots"][2], "standard", actor="system")
    # In last_accessible / waitlist_promotion, leave exactly 1 accessible seat at 10:15.
    if scenario in ("last_accessible", "waitlist_promotion") and "10:15" in meta["default_slots"]:
        slot_1015 = next(sl for sl in s["slots"] if sl["time"] == "10:15")
        for _ in range(max(0, slot_1015["accessible_total"] - 1)):
            reserve(s, "10:15", "accessible", actor="system")
        for _ in range(max(0, slot_1015["standard_total"] - 1)):
            reserve(s, "10:15", "standard", actor="system")
        # In the dedicated waitlist_promotion demo scenario, also fill later accessible seats
        # so 10:15 is genuinely the final accessible seat and a second request joins the waitlist.
        if scenario == "waitlist_promotion":
            for sl in s["slots"]:
                if sl["time"] > "10:15":
                    for _ in range(sl["accessible_total"]):
                        reserve(s, sl["time"], "accessible", actor="system")
    s["events"] = []
    if scenario == "waitlist_promotion":
        label = "waitlist promotion demo — 1 final accessible seat left at 10:15 IST"
    elif scenario == "last_accessible":
        label = "1 accessible seat left at 10:15 IST"
    else:
        label = "standard morning load"
    _log_event(
        s,
        "seeded",
        f"Fictional winter morning loaded for {meta['short_name']} ({label})",
        actor="system",
    )
    return copy.deepcopy(s)
