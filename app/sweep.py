"""Scheduled EventBridge Lambda sweep for non-sandbox venues.

Expires confirmed reservations that are past their window + grace_period_minutes
and promotes waiting visitors through the same optimistic-locking store.mutate() path.
Idempotent and safe under concurrent requests.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

from .config import settings
from .engine import IST, VENUE_CATALOG, today_ist, transition_status
from .store import Store

logger = logging.getLogger("warmwindow.sweep")


def _slot_end_minutes(slot_time: str) -> int:
    h, m = slot_time.split(":")
    return int(h) * 60 + int(m) + 15


def expire_overdue_bookings(
    state: Dict[str, Any],
    now_ist: Optional[datetime] = None,
) -> List[Dict[str, Any]]:
    """Mark overdue confirmed reservations expired and trigger FIFO waitlist promotion."""
    current = now_ist or datetime.now(IST)
    if state.get("date_ist") != current.strftime("%Y-%m-%d"):
        return []
    now_minutes = current.hour * 60 + current.minute
    grace = int(state.get("grace_period_minutes", 15))

    overdue_refs = [
        b["ref"]
        for b in state.get("bookings", [])
        if b["status"] == "confirmed"
        and b.get("slot")
        and now_minutes > _slot_end_minutes(b["slot"]) + grace
    ]
    expired: List[Dict[str, Any]] = []
    for ref in overdue_refs:
        booking, promoted = transition_status(state, ref, "expired", actor="eventbridge-sweep")
        expired.append({"ref": booking["ref"], "promoted": [p["ref"] for p in promoted]})
    return expired


def run_sweep(
    store: Store,
    session_id: str = "live",
    venue_ids: Optional[List[str]] = None,
    now_ist: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Sweep only non-sandbox partitions (never touches judge `s-*` demo sessions)."""
    if session_id.startswith("s-"):
        raise ValueError("Scheduled sweep refuses to mutate isolated sandbox sessions.")

    targets = venue_ids or [v["id"] for v in VENUE_CATALOG]
    summary: List[Dict[str, Any]] = []
    for vid in targets:
        date_str = (now_ist or datetime.now(IST)).strftime("%Y-%m-%d") if now_ist else today_ist()
        version, current_state = store.get_state(session_id, vid, date_ist=date_str)
        if version == 0:
            summary.append({"venue_id": vid, "expired": 0, "skipped": "no_state"})
            continue
        # Only write to DynamoDB if at least one confirmed reservation is actually overdue
        current = now_ist or datetime.now(IST)
        now_min = current.hour * 60 + current.minute
        grace = int(current_state.get("grace_period_minutes", 15))
        has_overdue = any(
            b["status"] == "confirmed" and b.get("slot") and now_min > _slot_end_minutes(b["slot"]) + grace
            for b in current_state.get("bookings", [])
        )
        if not has_overdue:
            summary.append({"venue_id": vid, "expired": 0})
            continue
        expired, _, meta = store.mutate(
            session_id,
            vid,
            lambda s: expire_overdue_bookings(s, now_ist=current),
            audit_label="sweep:expire_overdue",
            date_ist=date_str,
        )
        summary.append({
            "venue_id": vid,
            "expired": len(expired),
            "details": expired,
            "db_version": meta.version,
        })
    return {"session_id": session_id, "results": summary}


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """AWS Lambda entry point triggered every 5 minutes by EventBridge."""
    table = os.getenv("DYNAMODB_TABLE_NAME", settings.dynamodb_table_name)
    session_id = os.getenv("LIVE_PARTITION_SESSION_ID", "live")
    store = Store(
        endpoint_url=settings.dynamodb_endpoint_url or None,
        table_name=table,
        region_name=settings.aws_region,
        mode="dynamodb_local" if settings.dynamodb_endpoint_url else "dynamodb",
    )
    result = run_sweep(store, session_id=session_id)
    logger.info("Scheduled expiry sweep finished: %s", result)
    return result
