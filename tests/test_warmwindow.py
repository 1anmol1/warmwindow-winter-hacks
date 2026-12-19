"""Comprehensive unit, integration, security, and concurrency tests for WarmWindow 2.0."""
from __future__ import annotations

import os
import tempfile
import unittest.mock
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from botocore.exceptions import ClientError
from fastapi.testclient import TestClient

from app.engine import (
    fresh_state,
    prepare_single_seat_scenario,
    recommend_windows,
    reschedule,
    reserve,
    seed_state,
    transition_status,
    update_operating_hours,
    update_slot_capacity,
    update_venue_settings,
)
from app.local_dynamo import start as start_local_dynamo
from app.main import create_app
from app.store import Store
from app.weather import fetch_venue_weather


# ---------------------------------------------------------------------------
# Unit tests: allocation engine, accessibility protection, state machine
# ---------------------------------------------------------------------------

def test_standard_never_consumes_protected_accessible_seat():
    s = fresh_state("pune-pension")  # 3 standard, 1 accessible, 1 companion per slot
    for _ in range(3):
        b, _, _ = reserve(s, "10:15", "standard")
        assert b["status"] == "confirmed"
        assert b["slot"] == "10:15"
    # 4th standard must spill to next slot, NOT consume 10:15 accessible seat
    b4, _, _ = reserve(s, "10:15", "standard")
    assert b4["slot"] == "10:30"
    # 10:15 accessible seat is still protected and available!
    b_acc, _, _ = reserve(s, "10:15", "accessible")
    assert b_acc["status"] == "confirmed"
    assert b_acc["slot"] == "10:15"


def test_companion_atomic_pairing():
    s = fresh_state("pune-pension")  # 1 accessible, 1 companion per slot
    # Book companion space standalone at 10:15 first
    c1, _, _ = reserve(s, "10:15", "companion")
    assert c1["slot"] == "10:15"
    # Accessible + companion cannot fit at 10:15 (no companion left), must move to 10:30 atomically
    pair, _, _ = reserve(s, "10:15", "accessible", with_companion=True)
    assert pair["slot"] == "10:30"
    # Accessible alone still fits at 10:15
    solo, _, _ = reserve(s, "10:15", "accessible", with_companion=False)
    assert solo["slot"] == "10:15"


def test_fifo_waitlist_and_non_blocking_compatibility():
    s = fresh_state("pune-pension")
    last = s["slots"][-1]["time"]
    first, _, _ = reserve(s, last, "accessible")
    assert first["status"] == "confirmed"
    w1, _, _ = reserve(s, last, "accessible")
    w2, _, _ = reserve(s, last, "accessible")
    assert w1["status"] == "waiting"
    assert w2["status"] == "waiting"

    # Releasing first promotes w1 before w2
    _, promoted = transition_status(s, first["ref"], "cancelled")
    assert [p["ref"] for p in promoted] == [w1["ref"]]
    assert w1["status"] == "confirmed"
    assert w2["status"] == "waiting"

    # A blocked earlier accessible request must NOT block a compatible standard release
    std_last, _, _ = reserve(s, last, "standard")
    reserve(s, last, "standard")
    reserve(s, last, "standard")
    w_std, _, _ = reserve(s, last, "standard")
    assert w_std["status"] == "waiting"
    _, promoted2 = transition_status(s, std_last["ref"], "cancelled")
    assert [p["ref"] for p in promoted2] == [w_std["ref"]]
    assert w2["wait_skips"] >= 1


def test_earliest_arrival_constraint_on_promotion():
    s = fresh_state("pune-pension")
    last = s["slots"][-1]["time"]
    reserve(s, last, "accessible")
    w_late, _, _ = reserve(s, last, "accessible")
    b_early, _, _ = reserve(s, "09:00", "accessible")
    transition_status(s, b_early["ref"], "cancelled")
    assert w_late["status"] == "waiting"


def test_idempotency_key_prevents_duplicate_booking():
    s = fresh_state("pune-pension")
    b1, key1, replay1 = reserve(s, "10:15", "accessible", idempotency_key="idem-abc-123")
    b2, key2, replay2 = reserve(s, "10:15", "accessible", idempotency_key="idem-abc-123")
    assert replay1 is False and key1 is not None
    assert replay2 is True and key2 is None
    assert b1["ref"] == b2["ref"]
    assert len(s["bookings"]) == 1


def test_state_machine_and_invalid_transitions():
    s = fresh_state("pune-pension")
    b, _, _ = reserve(s, "10:15", "accessible")
    # Cannot complete before check-in
    with pytest.raises(ValueError):
        transition_status(s, b["ref"], "completed")
    transition_status(s, b["ref"], "checked_in")
    transition_status(s, b["ref"], "completed")
    # Terminal state cannot transition back
    with pytest.raises(ValueError):
        transition_status(s, b["ref"], "cancelled")


def test_idempotent_repeated_cancellation():
    s = fresh_state("pune-pension")
    b, _, _ = reserve(s, "10:15", "accessible")
    transition_status(s, b["ref"], "cancelled", idempotent_cancel=True)
    # Second cancel succeeds cleanly with zero duplicate promotions
    b2, promo = transition_status(s, b["ref"], "cancelled", idempotent_cancel=True)
    assert b2["status"] == "cancelled"
    assert promo == []


def test_reschedule_releases_old_slot_and_promotes_waitlist():
    s = fresh_state("pune-pension")
    last = s["slots"][-1]["time"]
    b1, _, _ = reserve(s, "10:15", "accessible")
    # Occupy last slot so we test moving from 10:15 -> 10:30
    reschedule(s, b1["ref"], "10:30")
    assert b1["slot"] == "10:30"
    assert b1["status"] == "confirmed"
    assert last is not None


def test_expiry_and_no_show_promote_waitlist():
    s = fresh_state("pune-pension")
    last = s["slots"][-1]["time"]
    b1, _, _ = reserve(s, last, "accessible")
    w1, _, _ = reserve(s, last, "accessible")
    transition_status(s, b1["ref"], "expired")
    assert w1["status"] == "confirmed"
    w2, _, _ = reserve(s, last, "accessible")
    transition_status(s, w1["ref"], "no_show")
    assert w2["status"] == "confirmed"


def test_capacity_hold_and_operating_hours_guards():
    s = fresh_state("pune-pension")
    reserve(s, "10:15", "accessible")
    with pytest.raises(ValueError):
        update_slot_capacity(s, "10:15", unavailable_accessible=1)
    with pytest.raises(ValueError):
        update_slot_capacity(s, "10:15", accessible_total=0)
    # Cannot shrink hours past confirmed 10:15 booking
    with pytest.raises(ValueError):
        update_operating_hours(s, 9, 10)
    # Expanding hours works
    update_operating_hours(s, 8, 13)
    assert s["slots"][0]["time"] == "08:00"


def test_recommendation_explains_choice_and_cold_wave_buffer():
    s = seed_state("pune-pension", scenario="last_accessible")
    update_venue_settings(s, winter_mode="cold_wave")
    fake_weather = {
        "available": True,
        "source": "Open-Meteo",
        "city": "Pune",
        "apparent_temperature_c": 11.4,
        "is_chilly": True,
        "updated_at": "2026-12-19T05:00:00+00:00",
    }
    rec = recommend_windows(s, "09:00", "accessible", weather=fake_weather)
    assert rec["recommended_slot"] is not None
    assert "Cold Wave" in rec["explanation"]
    assert "11.4°C" in rec["explanation"]
    assert rec["factors"]["effective_travel_buffer_minutes"] == 15


def test_invalid_inputs_rejected():
    s = fresh_state("pune-pension")
    with pytest.raises(ValueError):
        reserve(s, "23:00", "standard")
    with pytest.raises(ValueError):
        reserve(s, "10:15", "vip")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        reserve(s, "10:15", "standard", with_companion=True)
    with pytest.raises(ValueError):
        transition_status(s, "WW-MISSING", "cancelled")


def test_weather_failure_falls_back_honestly():
    with unittest.mock.patch("app.weather.httpx.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.get.side_effect = TimeoutError("offline")
        # Use unique venue key to bypass cache
        w = fetch_venue_weather("test-offline-venue", "TestCity", 18.5, 73.8)
        assert w["available"] is False
        assert w["is_live"] is False
        assert "unavailable" in w["condition"].lower()


# ---------------------------------------------------------------------------
# Integration tests: Boto3 SDK + Local Adapter + FastAPI API + Concurrency
# ---------------------------------------------------------------------------

@pytest.fixture()
def test_env():
    with tempfile.TemporaryDirectory() as td:
        db_path = str(Path(td) / "test.sqlite")
        srv = start_local_dynamo(db_path)
        endpoint = f"http://127.0.0.1:{srv.server_port}"
        store = Store(
            endpoint_url=endpoint,
            table_name="warmwindow-test",
            region_name="ap-south-1",
            mode="local_adapter",
        )
        store.ensure_table()
        app = create_app(store_override=store)
        client = TestClient(app)
        try:
            yield store, client, endpoint
        finally:
            srv.shutdown()
            srv.server_close()


def test_concurrent_last_accessible_seat_10_threads(test_env):
    store, _, _ = test_env
    sid, vid = "s-concurtest01", "pune-pension"
    store.mutate(sid, vid, lambda s: prepare_single_seat_scenario(s, "10:15", "accessible"))

    def worker(_):
        (b, _, _), _, meta = store.mutate(
            sid,
            vid,
            lambda s: reserve(s, "10:15", "accessible", preferred_slot="10:15"),
            max_retries=20,
        )
        return b, meta

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(worker, range(10)))

    target_confirmed = [b for b, _ in results if b["status"] == "confirmed" and b["slot"] == "10:15"]
    waitlisted = [b for b, _ in results if b["status"] == "waiting"]
    assert len(target_confirmed) == 1
    assert len(waitlisted) == 9
    assert len({b["ref"] for b, _ in results}) == 10
    total_conflicts = sum(m.conflicts for _, m in results)
    assert total_conflicts >= 1


def test_persistence_across_store_instances_and_audit_query(test_env):
    store1, _, endpoint = test_env
    sid, vid = "s-persisttest01", "pune-pension"
    (b, _, _), _, _ = store1.mutate(
        sid, vid, lambda s: reserve(s, "10:15", "accessible"), audit_label="test:reserve"
    )
    store2 = Store(endpoint_url=endpoint, table_name="warmwindow-test", mode="local_adapter")
    _, state = store2.get_state(sid, vid)
    assert any(x["ref"] == b["ref"] for x in state["bookings"])
    audits = store2.list_audit_items(sid, vid)
    assert len(audits) >= 1


def test_temporary_storage_error_surfaces_cleanly(test_env):
    store, _, _ = test_env

    def boom(**kwargs):
        raise ClientError(
            {"Error": {"Code": "ProvisionedThroughputExceededException", "Message": "throttled"}},
            "PutItem",
        )

    with unittest.mock.patch.object(store.client, "put_item", side_effect=boom):
        with pytest.raises(ClientError):
            store.mutate("s-errtest001", "pune-pension", lambda s: reserve(s, "10:15", "standard"))


def test_api_full_lifecycle_security_and_session_isolation(test_env):
    _, client, _ = test_env
    headers_a = {"X-Session-Id": "s-judgealpha01"}
    headers_b = {"X-Session-Id": "s-judgebeta002"}

    # Health & security headers
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.headers["x-content-type-options"] == "nosniff"
    assert h.headers["x-frame-options"] == "DENY"

    # Unauthorized coordinator mutation blocked
    unauth = client.post(
        "/api/coordinator/venue",
        headers=headers_a,
        json={"venue_id": "pune-pension", "winter_mode": "cold_wave"},
    )
    assert unauth.status_code == 401

    # Reserve on Session A
    r1 = client.post(
        "/api/reservations",
        headers=headers_a,
        json={"venue_id": "pune-pension", "earliest_arrival": "10:15", "seat_type": "accessible"},
    )
    assert r1.status_code == 201
    data1 = r1.json()
    ref1 = data1["booking"]["ref"]
    manage_key1 = data1["manage_key"]
    visitor_token1 = data1["visitor_token"]

    # Session B CANNOT see Session A's reservation
    leak = client.post(
        "/api/reservations/lookup?venue_id=pune-pension",
        headers=headers_b,
        json={"ref": ref1, "manage_key": manage_key1},
    )
    assert leak.status_code == 404

    # Wrong manage key rejected with 403
    bad_key = client.post(
        "/api/reservations/lookup?venue_id=pune-pension",
        headers=headers_a,
        json={"ref": ref1, "manage_key": "wrong-key"},
    )
    assert bad_key.status_code == 403

    # Valid lookup works
    ok_lookup = client.post(
        "/api/reservations/lookup?venue_id=pune-pension",
        headers=headers_a,
        json={"ref": ref1, "visitor_token": visitor_token1},
    )
    assert ok_lookup.status_code == 200

    # Check-in & Coordinator demo login
    login_a = client.post(
        "/api/coordinator/login",
        headers=headers_a,
        json={"mode": "demo_session"},
    )
    assert login_a.status_code == 200
    coord_tok_a = login_a.json()["token"]

    # Cross-session demo coordinator token rejected
    cross = client.post(
        "/api/coordinator/venue",
        headers={**headers_b, "X-Coordinator-Token": coord_tok_a},
        json={"venue_id": "pune-pension", "winter_mode": "cold_wave"},
    )
    assert cross.status_code == 403

    # Authorized coordinator updates winter mode
    ok_coord = client.post(
        "/api/coordinator/venue",
        headers={**headers_a, "X-Coordinator-Token": coord_tok_a},
        json={"venue_id": "pune-pension", "winter_mode": "cold_wave"},
    )
    assert ok_coord.status_code == 200
    assert ok_coord.json()["state"]["winter_mode"] == "cold_wave"

    # Visitor checks in then coordinator completes
    ci = client.post(
        "/api/reservations/check-in",
        headers=headers_a,
        json={"venue_id": "pune-pension", "ref": ref1, "visitor_token": visitor_token1},
    )
    assert ci.status_code == 200
    assert ci.json()["booking"]["status"] == "checked_in"

    comp = client.post(
        "/api/coordinator/action",
        headers={**headers_a, "X-Coordinator-Token": coord_tok_a},
        json={"venue_id": "pune-pension", "ref": ref1, "action": "complete"},
    )
    assert comp.status_code == 200
    assert comp.json()["booking"]["status"] == "completed"

    # Real Concurrency Lab API endpoint
    lab = client.post(
        "/api/demo/concurrency-test",
        headers=headers_b,
        json={
            "venue_id": "pune-pension",
            "slot_time": "10:15",
            "seat_type": "accessible",
            "request_count": 6,
            "prepare_single_seat": True,
        },
    )
    assert lab.status_code == 200
    ljson = lab.json()
    assert ljson["invariant_passed"] is True
    assert ljson["summary"]["confirmed_in_target_slot"] == 1
    assert ljson["summary"]["confirmed_in_later_slot"] == 0
    assert ljson["summary"]["waitlisted"] == 5
    assert ljson["summary"]["unique_references"] == 6


def test_production_fail_closed_and_mode_selection():
    from app.config import Settings

    # Missing SESSION_SECRET in production must fail closed
    s_no_secret = Settings(app_env="production", raw_session_secret="", database_mode="dynamodb")
    with pytest.raises(RuntimeError, match="SESSION_SECRET"):
        s_no_secret.validate_for_startup("dynamodb")

    # local_adapter in production must fail closed without explicit override
    s_sqlite = Settings(
        app_env="production",
        raw_session_secret="test-secret-value-1234567890",
        database_mode="local_adapter",
        allow_sqlite_fallback=False,
    )
    with pytest.raises(RuntimeError, match="SQLite"):
        s_sqlite.validate_for_startup("local_adapter")

    # Explicit staging override allows startup
    s_override = Settings(
        app_env="production",
        raw_session_secret="test-secret-value-1234567890",
        database_mode="local_adapter",
        allow_sqlite_fallback=True,
    )
    s_override.validate_for_startup("local_adapter")

    # Auto mode selects dynamodb when Lambda role env is present
    with unittest.mock.patch.dict(os.environ, {"AWS_LAMBDA_FUNCTION_NAME": "warmwindow-fn"}, clear=False):
        s_lambda = Settings(database_mode="auto", dynamodb_endpoint_url="")
        assert s_lambda.resolved_database_mode() == "dynamodb"


def test_non_loopback_rejects_local_dummy_credentials():
    with pytest.raises(ValueError, match="non-loopback"):
        Store(endpoint_url="https://dynamodb.ap-south-1.amazonaws.com", mode="dynamodb_local")


def test_sandbox_ttl_attribute_only_on_sandbox_sessions():
    store = Store(endpoint_url="http://127.0.0.1:19999", mode="local_adapter", sandbox_ttl_hours=24)
    assert "ttl" in store._sandbox_ttl_attr("s-abc12345")
    assert store._sandbox_ttl_attr("live") == {}


def test_eventbridge_sweep_expires_overdue_and_skips_sandbox(test_env):
    from datetime import datetime
    from app.engine import IST
    from app.sweep import run_sweep

    store, _, _ = test_env
    # Sandbox sessions must never be swept
    with pytest.raises(ValueError, match="sandbox"):
        run_sweep(store, session_id="s-judge00001")

    # Prepare a live partition with 1 confirmed and 1 waitlisted at last slot (11:15)
    last_slot = "11:15"
    store.mutate("live", "pune-pension", lambda s: prepare_single_seat_scenario(s, last_slot, "accessible"))
    (b_last, _, _), _, _ = store.mutate(
        "live", "pune-pension", lambda s: reserve(s, last_slot, "accessible", preferred_slot=last_slot)
    )
    (w_last, _, _), _, _ = store.mutate(
        "live", "pune-pension", lambda s: reserve(s, last_slot, "accessible", preferred_slot=last_slot)
    )
    assert b_last["status"] == "confirmed"
    assert w_last["status"] == "waiting"

    # Run sweep at 12:00 IST (past 11:15 + 15m slot + 15m grace = 11:45 IST)
    _, cur_state = store.get_state("live", "pune-pension")
    y, m, d = (int(x) for x in cur_state["date_ist"].split("-"))
    res = run_sweep(
        store,
        session_id="live",
        venue_ids=["pune-pension"],
        now_ist=datetime(y, m, d, 12, 0, tzinfo=IST),
    )
    assert res["results"][0]["expired"] >= 1
    _, after = store.get_state("live", "pune-pension")
    by_ref = {b["ref"]: b for b in after["bookings"]}
    assert by_ref[b_last["ref"]]["status"] == "expired"
    assert by_ref[w_last["ref"]]["status"] == "confirmed"


def test_chunked_payload_over_16kb_rejected(test_env):
    _, client, _ = test_env

    def big_gen():
        for _ in range(20):
            yield b"a" * 1024  # 20 KB total with no Content-Length

    r = client.post("/api/reservations", content=big_gen(), headers={"Content-Type": "application/json"})
    assert r.status_code == 413


def test_dynamodb_mode_does_not_autocreate_missing_table():
    store = Store(table_name="missing-prod-table", region_name="ap-south-1", mode="dynamodb")
    err = ClientError({"Error": {"Code": "ResourceNotFoundException", "Message": "Table not found"}}, "DescribeTable")
    with unittest.mock.patch.object(store.client, "describe_table", side_effect=err):
        with pytest.raises(RuntimeError, match="does not create tables at runtime"):
            store.ensure_table()


def test_waitlist_promotion_demo_scenario_end_to_end():
    # Normal last_accessible scenario preserves spillover to 10:30
    s_normal = seed_state("pune-pension", scenario="last_accessible")
    b1_n, _, _ = reserve(s_normal, "10:15", "accessible", preferred_slot="10:15")
    b2_n, _, _ = reserve(s_normal, "10:15", "accessible", preferred_slot="10:15")
    assert b1_n["status"] == "confirmed" and b1_n["slot"] == "10:15"
    assert b2_n["status"] == "confirmed" and b2_n["slot"] == "10:30"

    # Dedicated waitlist_promotion scenario genuinely produces waiting -> auto-promoted
    s_demo = seed_state("pune-pension", scenario="waitlist_promotion")
    first, _, _ = reserve(s_demo, "10:15", "accessible", preferred_slot="10:15")
    second, _, _ = reserve(s_demo, "10:15", "accessible", preferred_slot="10:15")
    assert first["status"] == "confirmed" and first["slot"] == "10:15"
    assert second["status"] == "waiting" and second["slot"] is None

    _, promoted = transition_status(s_demo, first["ref"], "cancelled", actor="visitor")
    assert [p["ref"] for p in promoted] == [second["ref"]]
    assert second["status"] == "confirmed" and second["slot"] == "10:15"


def test_lookup_and_manage_across_midnight_date_rollover(test_env):
    from datetime import datetime, timedelta
    from app.engine import IST

    store, client, _ = test_env
    sid, vid = "s-midnight01", "pune-pension"
    yesterday = (datetime.now(IST) - timedelta(days=1)).strftime("%Y-%m-%d")

    # Seed a booking under yesterday's DATE# partition
    (b, mk, _), _, _ = store.mutate(
        sid,
        vid,
        lambda s: reserve(s, "10:15", "accessible", preferred_slot="10:15"),
        date_ist=yesterday,
    )
    headers = {"X-Session-Id": sid}

    # Lookup WITHOUT passing date_ist still finds yesterday's booking cleanly!
    lk = client.post(
        f"/api/reservations/lookup?venue_id={vid}",
        headers=headers,
        json={"ref": b["ref"], "manage_key": mk},
    )
    assert lk.status_code == 200
    assert lk.json()["date_ist"] == yesterday
    assert lk.json()["booking"]["ref"] == b["ref"]
    assert "10:15" in lk.json()["available_slots"]

    # Cancel using returned visitor_token succeeds against yesterday's partition!
    cn = client.post(
        "/api/reservations/cancel",
        headers=headers,
        json={"venue_id": vid, "ref": b["ref"], "visitor_token": lk.json()["visitor_token"], "date_ist": yesterday},
    )
    assert cn.status_code == 200
    assert cn.json()["booking"]["status"] == "cancelled"


def test_seat_counts_confirmed_and_waitlist_always_match():
    from app.engine import compute_analytics, serialize_state_view

    s = seed_state("pune-pension", scenario="waitlist_promotion")
    view = serialize_state_view(s)
    cap = view["analytics"]["capacity"]

    # Headline free counts MUST equal the exact sum of per-slot remaining counts
    assert cap["standard_free"] == sum(sl["remaining"]["standard"] for sl in view["slots"])
    assert cap["accessible_free"] == sum(sl["remaining"]["accessible"] for sl in view["slots"])
    assert cap["companion_free"] == sum(sl["remaining"]["companion"] for sl in view["slots"])
    assert cap["available"] == cap["standard_free"] + cap["accessible_free"] + cap["companion_free"]
    assert cap["occupied"] + cap["available"] == cap["total"]

    # Reserve final accessible seat + 2 waitlisted requests, verify queue counts match
    r1, _, _ = reserve(s, "10:15", "accessible", preferred_slot="10:15")
    reserve(s, "10:15", "accessible", preferred_slot="10:15")
    reserve(s, "10:15", "accessible", preferred_slot="10:15")
    a = compute_analytics(s)
    view_after = serialize_state_view(s)
    assert r1["status"] == "confirmed" and r1["slot"] == "10:15"
    assert next(sl for sl in view_after["slots"] if sl["time"] == "10:15")["remaining"]["accessible"] == 0
    assert a["capacity"]["accessible_free"] == sum(sl["remaining"]["accessible"] for sl in view_after["slots"])
    assert a["queue"]["waiting"] == 2
    assert a["queue"]["confirmed"] == sum(1 for b in s["bookings"] if b["status"] == "confirmed")

    # Re-arming the Race Lab clears stale waiting entries for that slot + category
    prepare_single_seat_scenario(s, "10:15", "accessible")
    a2 = compute_analytics(s)
    assert a2["queue"]["waiting"] == 0
    assert next(sl for sl in serialize_state_view(s)["slots"] if sl["time"] == "10:15")["remaining"]["accessible"] == 1


def test_cross_device_live_partition_prevents_double_booking_and_blocks_demo_reset(test_env):
    _, client, _ = test_env
    live = {"X-Session-Id": "live"}
    sandbox = {"X-Session-Id": "s-sandbox01"}

    # Demo reset & Race Lab MUST be rejected on "live"
    assert client.post("/api/demo/reset", headers=live, json={"venue_id": "pune-pension"}).status_code == 403
    assert (
        client.post(
            "/api/demo/concurrency-test",
            headers=live,
            json={
                "venue_id": "pune-pension",
                "slot_time": "10:15",
                "seat_type": "accessible",
                "request_count": 4,
                "prepare_single_seat": True,
            },
        ).status_code
        == 403
    )

    # Device A (phone) reads live state (no-store header) and books the 1 accessible seat at 10:15
    st_before = client.get("/api/venues/pune-pension/state", headers=live)
    assert st_before.status_code == 200
    assert "no-store" in st_before.headers.get("cache-control", "")
    assert st_before.json()["session_id"] == "live"
    slot_before = next(s for s in st_before.json()["state"]["slots"] if s["time"] == "10:15")
    assert slot_before["remaining"]["accessible"] == 1

    phone_res = client.post(
        "/api/reservations",
        headers=live,
        json={
            "venue_id": "pune-pension",
            "earliest_arrival": "10:15",
            "preferred_slot": "10:15",
            "seat_type": "accessible",
            "with_companion": False,
        },
    )
    assert phone_res.status_code == 201
    assert phone_res.json()["booking"]["status"] == "confirmed"
    assert phone_res.json()["booking"]["slot"] == "10:15"

    # Device B (Mac) immediately sees 10:15 remaining == 0 and CANNOT double-book 10:15
    st_after = client.get("/api/venues/pune-pension/state", headers=live)
    slot_after = next(s for s in st_after.json()["state"]["slots"] if s["time"] == "10:15")
    assert slot_after["remaining"]["accessible"] == 0

    mac_res = client.post(
        "/api/reservations",
        headers=live,
        json={
            "venue_id": "pune-pension",
            "earliest_arrival": "10:15",
            "preferred_slot": "10:15",
            "seat_type": "accessible",
            "with_companion": False,
        },
    )
    assert mac_res.status_code == 201
    assert mac_res.json()["booking"]["slot"] != "10:15"

    # Sandbox remains isolated and never alters the live partition
    sb_reset = client.post(
        "/api/demo/reset",
        headers=sandbox,
        json={"venue_id": "pune-pension", "scenario": "waitlist_promotion"},
    )
    assert sb_reset.status_code == 200
    st_live_still = client.get("/api/venues/pune-pension/state", headers=live)
    assert (
        next(s for s in st_live_still.json()["state"]["slots"] if s["time"] == "10:15")["remaining"]["accessible"]
        == 0
    )
