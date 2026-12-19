"""WarmWindow 2.0 FastAPI application.

Serves both the structured JSON API (/api/*) and the built React SPA (frontend/dist)
so local development and AWS Lambda deployments run cleanly from one package.
"""
from __future__ import annotations

import logging
import threading
import time
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .auth import (
    generate_session_id,
    is_valid_session_id,
    make_coordinator_token,
    make_reservation_token,
    verify_hash,
    verify_token,
)
from .config import ROOT_DIR, settings
from .engine import (
    VENUE_CATALOG,
    get_venue_meta,
    now_utc_iso,
    prepare_single_seat_scenario,
    public_booking,
    recommend_windows,
    reschedule,
    reserve,
    seed_state,
    serialize_state_view,
    today_ist,
    transition_status,
    update_operating_hours,
    update_slot_capacity,
    update_venue_settings,
)
from .local_dynamo import start as start_local_dynamo
from .models import (
    CancelReservationRequest,
    CheckInRequest,
    ConcurrencyLabRequest,
    CoordinatorHoursRequest,
    CoordinatorLoginRequest,
    CoordinatorSlotUpdateRequest,
    CoordinatorStatusActionRequest,
    CoordinatorVenueUpdateRequest,
    CreateReservationRequest,
    LookupReservationRequest,
    RecommendRequest,
    RescheduleReservationRequest,
    ResetSessionRequest,
)
from .store import ConcurrencyConflictError, Store
from .weather import fetch_venue_weather

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("warmwindow")

DIST_DIR = ROOT_DIR / "frontend" / "dist"


# Simple per-process sliding-window rate limiter (works on single-instance dev/servers).
# On multi-instance AWS Lambda, API Gateway HTTP API throttling provides the distributed cap.
class RateLimiter:
    def __init__(self) -> None:
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, max_requests: int, window_seconds: int) -> bool:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= max_requests:
                return False
            q.append(now)
            return True


_rate_limiter = RateLimiter()
_local_dynamo_server = None
_store: Optional[Store] = None
_store_lock = threading.Lock()


def get_store() -> Store:
    global _store, _local_dynamo_server
    if _store is not None:
        return _store
    with _store_lock:
        if _store is not None:
            return _store
        mode = settings.resolved_database_mode()
        settings.validate_for_startup(mode)
        if mode == "dynamodb":
            s = Store(
                endpoint_url=settings.dynamodb_endpoint_url or None,
                table_name=settings.dynamodb_table_name,
                region_name=settings.aws_region,
                mode="dynamodb",
                sandbox_ttl_hours=settings.sandbox_ttl_hours,
            )
            s.ensure_table()
        elif mode == "dynamodb_local":
            s = Store(
                endpoint_url=settings.dynamodb_endpoint_url,
                table_name=settings.dynamodb_table_name,
                region_name=settings.aws_region,
                mode="dynamodb_local",
                sandbox_ttl_hours=settings.sandbox_ttl_hours,
            )
            s.ensure_table()
        else:
            _local_dynamo_server = start_local_dynamo(settings.local_db_path)
            endpoint = f"http://127.0.0.1:{_local_dynamo_server.server_port}"
            s = Store(
                endpoint_url=endpoint,
                table_name=settings.dynamodb_table_name,
                region_name=settings.aws_region,
                mode="local_adapter",
                sandbox_ttl_hours=settings.sandbox_ttl_hours,
            )
            s.ensure_table()
        logger.info("WarmWindow storage initialized: mode=%s table=%s", s.mode, s.table_name)
        _store = s
        return _store


def create_app(store_override: Optional[Store] = None) -> FastAPI:
    app = FastAPI(
        title="WarmWindow 2.0 API",
        description="Winter-aware, accessibility-first indoor waiting coordination platform powered by Boto3 & DynamoDB.",
        version="2.0.0",
        docs_url="/api/docs",
        redoc_url=None,
    )

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "OPTIONS"],
            allow_headers=["Content-Type", "X-Session-Id", "X-Coordinator-Token", "Idempotency-Key"],
        )

    @app.middleware("http")
    async def security_headers(request: Request, call_next: Any) -> Response:
        content_len = request.headers.get("content-length")
        if content_len:
            try:
                if int(content_len) > settings.max_body_bytes:
                    return JSONResponse({"error": "Request body too large (max 16 KB)."}, status_code=413)
            except ValueError:
                return JSONResponse({"error": "Invalid Content-Length."}, status_code=400)
        elif request.method in ("POST", "PUT", "PATCH"):
            # Enforce the 16 KB limit on chunked requests without a Content-Length header.
            total = 0
            chunks: List[bytes] = []
            async for chunk in request.stream():
                total += len(chunk)
                if total > settings.max_body_bytes:
                    return JSONResponse({"error": "Request body too large (max 16 KB)."}, status_code=413)
                chunks.append(chunk)
            body_bytes = b"".join(chunks)

            async def _receive() -> Dict[str, Any]:
                return {"type": "http.request", "body": body_bytes, "more_body": False}

            request._receive = _receive  # type: ignore[attr-defined]
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store, max-age=0"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "img-src 'self' data: blob:; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "script-src 'self'; "
            "connect-src 'self'; "
            "frame-ancestors 'none'"
        )
        return response

    def active_store() -> Store:
        return store_override if store_override is not None else get_store()

    def client_ip(request: Request) -> str:
        fwd = request.headers.get("x-forwarded-for")
        if fwd:
            return fwd.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    def resolve_session_id(
        x_session_id: Optional[str] = Header(default=None, alias="X-Session-Id"),
        session_id_q: Optional[str] = Query(default=None, alias="session_id"),
    ) -> str:
        candidate = (x_session_id or session_id_q or "").strip()
        if is_valid_session_id(candidate):
            return candidate
        return generate_session_id()

    def require_coordinator(
        session_id: str,
        x_coordinator_token: Optional[str],
    ) -> Dict[str, Any]:
        claims = verify_token(x_coordinator_token)
        if not claims or claims.get("kind") != "coordinator":
            raise HTTPException(
                status_code=401,
                detail="Coordinator authorization required. Sign in to Coordinator Mode first.",
            )
        scope = claims.get("scope")
        if scope == "demo_session" and claims.get("sid") != session_id:
            raise HTTPException(
                status_code=403,
                detail="Demo coordinator token is scoped to a different isolated session.",
            )
        return claims

    def verify_visitor_ownership(
        booking: Dict[str, Any],
        session_id: str,
        venue_id: str,
        manage_key: Optional[str],
        visitor_token: Optional[str],
    ) -> None:
        if visitor_token:
            claims = verify_token(visitor_token)
            if (
                claims
                and claims.get("kind") == "reservation"
                and claims.get("ref") == booking["ref"]
                and claims.get("sid") == session_id
                and claims.get("vid") == venue_id
            ):
                return
        if manage_key and verify_hash(manage_key, booking.get("manage_key_hash", "")):
            return
        raise HTTPException(
            status_code=403,
            detail="Missing or invalid reservation ownership key. Use your manage key or the device that reserved this seat.",
        )

    @app.api_route("/api/health", methods=["GET", "HEAD"])
    def health(store: Store = Depends(active_store)) -> Dict[str, Any]:
        st = store.check_health()
        return {
            "status": "ok" if st.get("ok") else "degraded",
            "version": "2.0.0",
            "timestamp": now_utc_iso(),
            "date_ist": today_ist(),
            "storage": st,
            "ephemeral_storage_warning": store.mode == "local_adapter" and settings.app_env == "production",
        }

    @app.get("/api/meta")
    def meta(store: Store = Depends(active_store)) -> Dict[str, Any]:
        return {
            "app": "WarmWindow",
            "version": "2.0.0",
            "tagline": "A warmer way to wait.",
            "timezone": "Asia/Kolkata",
            "date_ist": today_ist(),
            "storage": {
                "mode": store.mode,
                "mode_label": store.mode_label,
                "table_name": store.table_name,
                "region": store.region_name,
                "is_real_aws_cloud": store.is_real_aws_cloud,
                "is_official_dynamodb_local": store.is_official_dynamodb_local,
                "ephemeral_warning": store.mode == "local_adapter" and settings.app_env == "production",
            },
            "demo_mode": settings.demo_mode,
            "coordinator_passcode_configured": bool(settings.coordinator_access_code),
            "venues": VENUE_CATALOG,
            "notice": "Fictional demonstration venues only. Not a government or emergency service.",
        }

    @app.post("/api/session/init")
    def init_session(
        req: ResetSessionRequest,
        session_id: str = Depends(resolve_session_id),
        store: Store = Depends(active_store),
    ) -> Dict[str, Any]:
        venue_id = req.venue_id or VENUE_CATALOG[0]["id"]
        get_venue_meta(venue_id)
        version, state = store.get_state(session_id, venue_id)
        return {
            "session_id": session_id,
            "version": version,
            "state": serialize_state_view(state),
        }

    @app.get("/api/venues/{venue_id}/weather")
    def venue_weather(venue_id: str) -> Dict[str, Any]:
        try:
            v = get_venue_meta(venue_id)
        except ValueError:
            raise HTTPException(status_code=404, detail="Venue not found.")
        return fetch_venue_weather(v["id"], v["city"], v["lat"], v["lon"])

    @app.get("/api/venues/{venue_id}/state")
    def get_venue_state(
        venue_id: str,
        session_id: str = Depends(resolve_session_id),
        store: Store = Depends(active_store),
        include_weather: bool = Query(default=False),
    ) -> Dict[str, Any]:
        try:
            v = get_venue_meta(venue_id)
        except ValueError:
            raise HTTPException(status_code=404, detail="Venue not found.")
        version, state = store.get_state(session_id, venue_id)
        resp: Dict[str, Any] = {
            "session_id": session_id,
            "version": version,
            "storage_mode": store.mode,
            "storage_label": store.mode_label,
            "state": serialize_state_view(state),
        }
        if include_weather:
            resp["weather"] = fetch_venue_weather(v["id"], v["city"], v["lat"], v["lon"])
        return resp

    @app.post("/api/venues/{venue_id}/recommend")
    def recommend(
        venue_id: str,
        req: RecommendRequest,
        session_id: str = Depends(resolve_session_id),
        store: Store = Depends(active_store),
    ) -> Dict[str, Any]:
        try:
            v = get_venue_meta(venue_id)
            _, state = store.get_state(session_id, venue_id)
            weather = fetch_venue_weather(v["id"], v["city"], v["lat"], v["lon"])
            rec = recommend_windows(
                state=state,
                earliest_arrival=req.earliest_arrival,
                seat_type=req.seat_type,
                with_companion=req.with_companion,
                preferred_slot=req.preferred_slot,
                travel_buffer_minutes=req.travel_buffer_minutes,
                weather=weather,
            )
            return {"recommendation": rec, "weather": weather}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/reservations", status_code=201)
    def create_reservation(
        req: CreateReservationRequest,
        request: Request,
        session_id: str = Depends(resolve_session_id),
        store: Store = Depends(active_store),
        idempotency_header: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    ) -> Dict[str, Any]:
        if not _rate_limiter.allow(f"res:{client_ip(request)}", 40, 60):
            raise HTTPException(status_code=429, detail="Too many requests. Please pause briefly and retry.")
        idem = req.idempotency_key or (idempotency_header.strip() if idempotency_header else None)
        try:
            get_venue_meta(req.venue_id)
            (booking, raw_key, replayed), state, meta_info = store.mutate(
                session_id,
                req.venue_id,
                lambda s: reserve(
                    s,
                    earliest_arrival=req.earliest_arrival,
                    seat_type=req.seat_type,
                    with_companion=req.with_companion,
                    preferred_slot=req.preferred_slot,
                    travel_buffer_minutes=req.travel_buffer_minutes,
                    booked_by=req.booked_by,
                    idempotency_key=idem,
                    actor="visitor",
                ),
                audit_label=f"reserve:{req.seat_type}:{req.earliest_arrival}",
            )
            visitor_token = make_reservation_token(booking["ref"], session_id, req.venue_id)
            return {
                "session_id": session_id,
                "booking": public_booking(booking),
                "manage_key": raw_key,
                "visitor_token": visitor_token,
                "replayed": replayed,
                "write_meta": {
                    "version": meta_info.version,
                    "retries": meta_info.retries,
                    "conflicts": meta_info.conflicts,
                    "elapsed_ms": meta_info.elapsed_ms,
                },
                "state": serialize_state_view(state),
            }
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except ConcurrencyConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc))

    @app.post("/api/reservations/lookup")
    def lookup_reservation(
        req: LookupReservationRequest,
        venue_id: str = Query(default="pune-pension"),
        session_id: str = Depends(resolve_session_id),
        store: Store = Depends(active_store),
    ) -> Dict[str, Any]:
        try:
            get_venue_meta(venue_id)
        except ValueError:
            raise HTTPException(status_code=404, detail="Venue not found.")
        ref_norm = req.ref.strip().upper()
        found_date, state, booking = store.find_booking_state(
            session_id, venue_id, ref_norm, preferred_date=req.date_ist
        )
        if not booking or not state or not found_date:
            raise HTTPException(
                status_code=404,
                detail="Reservation not found in this workspace (it may have been cleared by a demo reset or expired).",
            )
        verify_visitor_ownership(booking, session_id, venue_id, req.manage_key, req.visitor_token)
        wait_position = None
        if booking["status"] == "waiting":
            waiters = [b for b in state["bookings"] if b["status"] == "waiting" and b["seat_type"] == booking["seat_type"]]
            wait_position = next((i + 1 for i, b in enumerate(waiters) if b["ref"] == ref_norm), None)
        return {
            "booking": public_booking(booking),
            "date_ist": found_date,
            "available_slots": [sl["time"] for sl in state.get("slots", [])],
            "wait_position_in_category": wait_position,
            "venue": get_venue_meta(venue_id),
            "arrival_instructions": state.get("arrival_instructions"),
            "winter_mode": state.get("winter_mode"),
            "visitor_token": make_reservation_token(booking["ref"], session_id, venue_id),
        }

    @app.post("/api/reservations/cancel")
    def cancel_reservation(
        req: CancelReservationRequest,
        session_id: str = Depends(resolve_session_id),
        store: Store = Depends(active_store),
    ) -> Dict[str, Any]:
        try:
            get_venue_meta(req.venue_id)
            ref_norm = req.ref.strip().upper()
            found_date, current_state, existing = store.find_booking_state(
                session_id, req.venue_id, ref_norm, preferred_date=req.date_ist
            )
            if not existing or not current_state or not found_date:
                raise HTTPException(status_code=404, detail="Reservation reference not found.")
            verify_visitor_ownership(existing, session_id, req.venue_id, req.manage_key, req.visitor_token)

            (booking, promoted), state, meta_info = store.mutate(
                session_id,
                req.venue_id,
                lambda s: transition_status(s, ref_norm, "cancelled", actor="visitor", idempotent_cancel=True),
                audit_label=f"cancel:{ref_norm}",
                date_ist=found_date,
            )
            return {
                "booking": public_booking(booking),
                "date_ist": found_date,
                "promoted": [public_booking(p) for p in promoted],
                "write_meta": {"version": meta_info.version, "conflicts": meta_info.conflicts},
                "state": serialize_state_view(state),
            }
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/reservations/reschedule")
    def reschedule_reservation(
        req: RescheduleReservationRequest,
        session_id: str = Depends(resolve_session_id),
        store: Store = Depends(active_store),
    ) -> Dict[str, Any]:
        try:
            get_venue_meta(req.venue_id)
            ref_norm = req.ref.strip().upper()
            found_date, current_state, existing = store.find_booking_state(
                session_id, req.venue_id, ref_norm, preferred_date=req.date_ist
            )
            if not existing or not current_state or not found_date:
                raise HTTPException(status_code=404, detail="Reservation reference not found.")
            verify_visitor_ownership(existing, session_id, req.venue_id, req.manage_key, req.visitor_token)

            (booking, promoted), state, _ = store.mutate(
                session_id,
                req.venue_id,
                lambda s: reschedule(s, ref_norm, req.new_earliest_arrival, actor="visitor"),
                audit_label=f"reschedule:{ref_norm}:{req.new_earliest_arrival}",
                date_ist=found_date,
            )
            return {
                "booking": public_booking(booking),
                "date_ist": found_date,
                "available_slots": [sl["time"] for sl in state.get("slots", [])],
                "promoted": [public_booking(p) for p in promoted],
                "state": serialize_state_view(state),
            }
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/reservations/check-in")
    def visitor_check_in(
        req: CheckInRequest,
        session_id: str = Depends(resolve_session_id),
        store: Store = Depends(active_store),
    ) -> Dict[str, Any]:
        try:
            get_venue_meta(req.venue_id)
            ref_norm = req.ref.strip().upper()
            found_date, current_state, existing = store.find_booking_state(
                session_id, req.venue_id, ref_norm, preferred_date=req.date_ist
            )
            if not existing or not current_state or not found_date:
                raise HTTPException(status_code=404, detail="Reservation reference not found.")
            verify_visitor_ownership(existing, session_id, req.venue_id, req.manage_key, req.visitor_token)

            (booking, _), state, _ = store.mutate(
                session_id,
                req.venue_id,
                lambda s: transition_status(s, ref_norm, "checked_in", actor="visitor"),
                audit_label=f"check_in:{ref_norm}",
                date_ist=found_date,
            )
            return {
                "booking": public_booking(booking),
                "date_ist": found_date,
                "state": serialize_state_view(state),
            }
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    # --- Coordinator Authentication & Protected Actions ---

    @app.post("/api/coordinator/login")
    def coordinator_login(
        req: CoordinatorLoginRequest,
        session_id: str = Depends(resolve_session_id),
    ) -> Dict[str, Any]:
        if req.mode == "demo_session":
            if not settings.demo_mode:
                raise HTTPException(status_code=403, detail="Demo coordinator mode is disabled.")
            token = make_coordinator_token(session_id, scope="demo_session")
            return {
                "token": token,
                "scope": "demo_session",
                "session_id": session_id,
                "note": "Authorized strictly for your isolated fictional demo session.",
            }
        # Passcode mode
        if not settings.coordinator_access_code:
            raise HTTPException(status_code=403, detail="No global coordinator passcode is configured on this server.")
        import hmac as _hmac
        if not req.passcode or not _hmac.compare_digest(req.passcode, settings.coordinator_access_code):
            raise HTTPException(status_code=401, detail="Invalid coordinator passcode.")
        token = make_coordinator_token(session_id, scope="global")
        return {"token": token, "scope": "global", "session_id": session_id}

    @app.post("/api/coordinator/action")
    def coordinator_action(
        req: CoordinatorStatusActionRequest,
        session_id: str = Depends(resolve_session_id),
        x_coordinator_token: Optional[str] = Header(default=None, alias="X-Coordinator-Token"),
        store: Store = Depends(active_store),
    ) -> Dict[str, Any]:
        require_coordinator(session_id, x_coordinator_token)
        action_map = {
            "check_in": "checked_in",
            "complete": "completed",
            "cancel": "cancelled",
            "no_show": "no_show",
            "expire": "expired",
        }
        target = action_map[req.action]
        try:
            get_venue_meta(req.venue_id)
            (booking, promoted), state, meta_info = store.mutate(
                session_id,
                req.venue_id,
                lambda s: transition_status(
                    s,
                    req.ref,
                    target,
                    actor="coordinator",
                    idempotent_cancel=(target == "cancelled"),
                ),
                audit_label=f"coord:{req.action}:{req.ref.upper()}",
            )
            return {
                "booking": public_booking(booking),
                "promoted": [public_booking(p) for p in promoted],
                "write_meta": {"version": meta_info.version, "conflicts": meta_info.conflicts},
                "state": serialize_state_view(state),
            }
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/coordinator/slot")
    def coordinator_slot(
        req: CoordinatorSlotUpdateRequest,
        session_id: str = Depends(resolve_session_id),
        x_coordinator_token: Optional[str] = Header(default=None, alias="X-Coordinator-Token"),
        store: Store = Depends(active_store),
    ) -> Dict[str, Any]:
        require_coordinator(session_id, x_coordinator_token)
        try:
            get_venue_meta(req.venue_id)
            slot, state, _ = store.mutate(
                session_id,
                req.venue_id,
                lambda s: update_slot_capacity(
                    s,
                    req.slot_time,
                    standard_total=req.standard_total,
                    accessible_total=req.accessible_total,
                    companion_total=req.companion_total,
                    unavailable_standard=req.unavailable_standard,
                    unavailable_accessible=req.unavailable_accessible,
                    unavailable_companion=req.unavailable_companion,
                ),
                audit_label=f"coord:slot:{req.slot_time}",
            )
            return {"slot": slot, "state": serialize_state_view(state)}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/coordinator/venue")
    def coordinator_venue(
        req: CoordinatorVenueUpdateRequest,
        session_id: str = Depends(resolve_session_id),
        x_coordinator_token: Optional[str] = Header(default=None, alias="X-Coordinator-Token"),
        store: Store = Depends(active_store),
    ) -> Dict[str, Any]:
        require_coordinator(session_id, x_coordinator_token)
        try:
            get_venue_meta(req.venue_id)
            _, state, _ = store.mutate(
                session_id,
                req.venue_id,
                lambda s: update_venue_settings(
                    s,
                    winter_mode=req.winter_mode,
                    arrival_instructions=req.arrival_instructions,
                    grace_period_minutes=req.grace_period_minutes,
                    travel_buffer_default=req.travel_buffer_default,
                    is_open=req.is_open,
                    closed_reason=req.closed_reason,
                ),
                audit_label=f"coord:venue:{req.winter_mode or 'settings'}",
            )
            return {"state": serialize_state_view(state)}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/coordinator/hours")
    def coordinator_hours(
        req: CoordinatorHoursRequest,
        session_id: str = Depends(resolve_session_id),
        x_coordinator_token: Optional[str] = Header(default=None, alias="X-Coordinator-Token"),
        store: Store = Depends(active_store),
    ) -> Dict[str, Any]:
        require_coordinator(session_id, x_coordinator_token)
        try:
            get_venue_meta(req.venue_id)
            _, state, _ = store.mutate(
                session_id,
                req.venue_id,
                lambda s: update_operating_hours(s, req.start_hour, req.end_hour),
                audit_label=f"coord:hours:{req.start_hour}-{req.end_hour}",
            )
            return {"state": serialize_state_view(state)}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/api/coordinator/audit")
    def coordinator_audit(
        venue_id: str = Query(default="pune-pension"),
        session_id: str = Depends(resolve_session_id),
        x_coordinator_token: Optional[str] = Header(default=None, alias="X-Coordinator-Token"),
        store: Store = Depends(active_store),
    ) -> Dict[str, Any]:
        require_coordinator(session_id, x_coordinator_token)
        items = store.list_audit_items(session_id, venue_id, limit=25)
        return {"audit_items": items, "storage_mode": store.mode}

    # --- Isolated Demo Sandbox & Real Concurrency Lab ---

    @app.post("/api/demo/reset")
    def reset_demo_session(
        req: ResetSessionRequest,
        request: Request,
        session_id: str = Depends(resolve_session_id),
        store: Store = Depends(active_store),
    ) -> Dict[str, Any]:
        if not settings.demo_mode:
            raise HTTPException(status_code=403, detail="Demo mode is disabled.")
        if session_id == "live":
            raise HTTPException(
                status_code=403,
                detail="Demo reset is sandbox-only and cannot modify live venue bookings.",
            )
        if not _rate_limiter.allow(f"reset:{client_ip(request)}", 20, 60):
            raise HTTPException(status_code=429, detail="Reset rate limit reached. Wait a few seconds.")
        venue_id = req.venue_id or VENUE_CATALOG[0]["id"]
        try:
            get_venue_meta(venue_id)
            def _do_reset(s: Dict[str, Any]) -> None:
                fresh = seed_state(venue_id=venue_id, scenario=req.scenario)
                s.clear()
                s.update(fresh)
            _, state, meta_info = store.mutate(
                session_id,
                venue_id,
                _do_reset,
                audit_label=f"demo:reset:{req.scenario}",
            )
            return {
                "session_id": session_id,
                "version": meta_info.version,
                "state": serialize_state_view(state),
            }
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.post("/api/demo/concurrency-test")
    def run_concurrency_lab(
        req: ConcurrencyLabRequest,
        request: Request,
        session_id: str = Depends(resolve_session_id),
        store: Store = Depends(active_store),
    ) -> Dict[str, Any]:
        """Real bounded multi-threaded contention test against Boto3 conditional PutItem.

        Never hardcoded. Strictly scoped to the caller's isolated demo session.
        """
        if not settings.demo_mode:
            raise HTTPException(status_code=403, detail="Demo lab is disabled.")
        if session_id == "live":
            raise HTTPException(
                status_code=403,
                detail="Race Lab is sandbox-only and cannot modify live venue bookings.",
            )
        if not _rate_limiter.allow(f"lab:{client_ip(request)}", 6, 60):
            raise HTTPException(status_code=429, detail="Concurrency lab is rate-limited (6 runs/min). Please pause briefly.")
        if req.request_count > settings.max_concurrent_lab_requests:
            raise HTTPException(status_code=400, detail="Request count exceeds safety cap.")

        try:
            get_venue_meta(req.venue_id)
            if req.prepare_single_seat:
                store.mutate(
                    session_id,
                    req.venue_id,
                    lambda s: prepare_single_seat_scenario(s, req.slot_time, req.seat_type),
                    audit_label=f"lab:prepare:{req.seat_type}:{req.slot_time}",
                )

            barrier = threading.Barrier(req.request_count, timeout=3.0)

            def _worker(idx: int) -> Dict[str, Any]:
                try:
                    barrier.wait()
                except threading.BrokenBarrierError:
                    pass
                (booking, _, _), _, wmeta = store.mutate(
                    session_id,
                    req.venue_id,
                    lambda s: reserve(
                        s,
                        earliest_arrival=req.slot_time,
                        preferred_slot=req.slot_time,
                        seat_type=req.seat_type,
                        with_companion=False,
                        booked_by="self",
                        actor=f"race-worker-{idx + 1}",
                    ),
                    max_retries=20,
                    audit_label=f"lab:worker-{idx + 1}",
                )
                return {
                    "worker": idx + 1,
                    "ref": booking["ref"],
                    "status": booking["status"],
                    "slot": booking.get("slot"),
                    "db_version": wmeta.version,
                    "retries": wmeta.retries,
                    "conflicts": wmeta.conflicts,
                    "elapsed_ms": wmeta.elapsed_ms,
                }

            started = time.perf_counter()
            with ThreadPoolExecutor(max_workers=req.request_count) as pool:
                outcomes: List[Dict[str, Any]] = list(pool.map(_worker, range(req.request_count)))
            total_ms = round((time.perf_counter() - started) * 1000, 2)

            confirmed_target = sum(1 for o in outcomes if o["status"] == "confirmed" and o["slot"] == req.slot_time)
            waitlisted = sum(1 for o in outcomes if o["status"] == "waiting")
            confirmed_later = sum(1 for o in outcomes if o["status"] == "confirmed" and o["slot"] != req.slot_time)
            total_conflicts = sum(o["conflicts"] for o in outcomes)

            version, final_state = store.get_state(session_id, req.venue_id)
            # Order by actual DynamoDB commit order (db_version) so Visitor #1 is genuinely
            # the first request that won the conditional write; keep thread_id for transparency.
            ordered_outcomes = sorted(outcomes, key=lambda o: o["db_version"])
            for rank, item in enumerate(ordered_outcomes, start=1):
                item["thread_id"] = item["worker"]
                item["worker"] = rank

            return {
                "session_id": session_id,
                "venue_id": req.venue_id,
                "slot_time": req.slot_time,
                "seat_type": req.seat_type,
                "storage_mode": store.mode,
                "storage_label": store.mode_label,
                "request_count": req.request_count,
                "invariant_passed": confirmed_target == 1,
                "summary": {
                    "confirmed_in_target_slot": confirmed_target,
                    "confirmed_in_later_slot": confirmed_later,
                    "waitlisted": waitlisted,
                    "total_conditional_conflicts": total_conflicts,
                    "unique_references": len({o["ref"] for o in outcomes}),
                    "final_db_version": version,
                    "total_elapsed_ms": total_ms,
                },
                "outcomes": ordered_outcomes,
                "state": serialize_state_view(final_state),
            }
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except ConcurrencyConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc))

    # --- Serve built React SPA if present ---
    if DIST_DIR.exists():
        assets_dir = DIST_DIR / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.api_route("/{full_path:path}", methods=["GET", "HEAD"])
        def spa_fallback(full_path: str) -> Response:
            if full_path.startswith("api/"):
                return JSONResponse({"error": "Not found"}, status_code=404)
            candidate = (DIST_DIR / full_path).resolve()
            if full_path and candidate.is_file() and str(candidate).startswith(str(DIST_DIR.resolve())):
                return FileResponse(str(candidate))
            index_file = DIST_DIR / "index.html"
            if index_file.is_file():
                return FileResponse(str(index_file))
            return JSONResponse({"message": "WarmWindow 2.0 API running. Build frontend with npm run build."}, status_code=200)
    else:
        @app.get("/")
        def root_notice() -> Dict[str, Any]:
            return {
                "app": "WarmWindow 2.0 API",
                "message": "Frontend build not found at frontend/dist. Run `cd frontend && npm run build`.",
                "docs": "/api/docs",
            }

    return app


app = create_app()
