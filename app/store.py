"""Boto3 DynamoDB persistence layer with optimistic concurrency control.

Uses the same Boto3 DynamoDB client calls across:
  1. Amazon DynamoDB (real AWS cloud service)
  2. Official AWS DynamoDB Local (Java jar)
  3. Custom local SQLite-backed DynamoDB protocol adapter (offline dev only)

Key design:
  - State record: pk = "SESSION#<session_id>#VENUE#<venue_id>", sk = "DATE#<YYYY-MM-DD>"
  - Audit record: pk = "SESSION#<session_id>#VENUE#<venue_id>", sk = "EVENT#<iso_ts>#<seq>"
  - Sandbox sessions (session_id starting with "s-") include a numeric `ttl` attribute
    for automatic DynamoDB TTL cleanup.
"""
from __future__ import annotations

import json
import random
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple, TypeVar
from urllib.parse import urlparse

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from .engine import now_utc_iso, seed_state, today_ist

T = TypeVar("T")

MODE_LABELS = {
    "dynamodb": "AWS DynamoDB (Cloud)",
    "dynamodb_local": "AWS DynamoDB Local (Official JAR via Boto3)",
    "local_adapter": "Local SQLite Adapter (staging/offline — NOT AWS DynamoDB)",
}


def _is_loopback_url(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return host in ("127.0.0.1", "localhost", "::1")


def _is_sandbox_session(session_id: str) -> bool:
    return session_id.startswith("s-")


@dataclass
class MutationMeta:
    version: int
    retries: int
    conflicts: int
    elapsed_ms: float
    pk: str
    sk: str


class ConcurrencyConflictError(RuntimeError):
    """Raised when optimistic locking retries are exhausted under extreme contention."""


class Store:
    def __init__(
        self,
        endpoint_url: Optional[str] = None,
        table_name: Optional[str] = None,
        region_name: str = "ap-south-1",
        mode: str = "local_adapter",
        sandbox_ttl_hours: int = 48,
    ) -> None:
        self.table_name = table_name or "warmwindow"
        self.mode = mode
        self.endpoint_url = endpoint_url
        self.region_name = region_name
        self.sandbox_ttl_hours = sandbox_ttl_hours

        client_kwargs: Dict[str, Any] = {
            "region_name": region_name,
            "config": Config(
                connect_timeout=3,
                read_timeout=6,
                retries={"max_attempts": 1},  # App owns conditional-write retry + jitter
            ),
        }
        if endpoint_url:
            client_kwargs["endpoint_url"] = endpoint_url
            if mode in ("local_adapter", "dynamodb_local"):
                if not _is_loopback_url(endpoint_url):
                    raise ValueError(
                        f"Refusing to attach local dummy credentials to non-loopback endpoint: {endpoint_url}"
                    )
                # Dummy credentials required by DynamoDB Local 3.x (alphanumeric only;
                # hyphens trigger UnrecognizedClientException). Only ever used on loopback.
                client_kwargs["aws_access_key_id"] = "fakeMyKeyId"
                client_kwargs["aws_secret_access_key"] = "fakeSecretAccessKey"
                client_kwargs["aws_session_token"] = ""

        self.client = boto3.client("dynamodb", **client_kwargs)

    @property
    def mode_label(self) -> str:
        return MODE_LABELS.get(self.mode, self.mode)

    @property
    def is_real_aws_cloud(self) -> bool:
        return self.mode == "dynamodb"

    @property
    def is_official_dynamodb_local(self) -> bool:
        return self.mode == "dynamodb_local"

    @staticmethod
    def state_keys(session_id: str, venue_id: str, date_ist: Optional[str] = None) -> Tuple[str, str]:
        d = date_ist or today_ist()
        return f"SESSION#{session_id}#VENUE#{venue_id}", f"DATE#{d}"

    def _sandbox_ttl_attr(self, session_id: str) -> Dict[str, Dict[str, str]]:
        if not _is_sandbox_session(session_id):
            return {}
        expires_epoch = int(time.time()) + self.sandbox_ttl_hours * 3600
        return {"ttl": {"N": str(expires_epoch)}}

    def ensure_table(self) -> None:
        """Verify table exists in production (never auto-create); create only for local dev/testing."""
        try:
            self.client.describe_table(TableName=self.table_name)
            return
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code != "ResourceNotFoundException":
                raise
            if self.mode == "dynamodb":
                raise RuntimeError(
                    f"DynamoDB table '{self.table_name}' does not exist in region '{self.region_name}'. "
                    "WarmWindow does not create tables at runtime in production. Create it once with:\n"
                    f"  aws dynamodb create-table --table-name {self.table_name} "
                    "--attribute-definitions AttributeName=pk,AttributeType=S AttributeName=sk,AttributeType=S "
                    "--key-schema AttributeName=pk,KeyType=HASH AttributeName=sk,KeyType=RANGE "
                    f"--billing-mode PAY_PER_REQUEST --region {self.region_name}"
                ) from exc

        self.client.create_table(
            TableName=self.table_name,
            BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[
                {"AttributeName": "pk", "AttributeType": "S"},
                {"AttributeName": "sk", "AttributeType": "S"},
            ],
            KeySchema=[
                {"AttributeName": "pk", "KeyType": "HASH"},
                {"AttributeName": "sk", "KeyType": "RANGE"},
            ],
        )

    def get_state(
        self,
        session_id: str,
        venue_id: str,
        date_ist: Optional[str] = None,
    ) -> Tuple[int, Dict[str, Any]]:
        pk, sk = self.state_keys(session_id, venue_id, date_ist)
        resp = self.client.get_item(
            TableName=self.table_name,
            Key={"pk": {"S": pk}, "sk": {"S": sk}},
            ConsistentRead=True,
        )
        item = resp.get("Item")
        if not item:
            return 0, seed_state(venue_id=venue_id, scenario="last_accessible")
        return int(item["version"]["N"]), json.loads(item["payload"]["S"])

    def find_booking_state(
        self,
        session_id: str,
        venue_id: str,
        ref: str,
        preferred_date: Optional[str] = None,
    ) -> Tuple[Optional[str], Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        """Locate a booking by reference across preferred_date, today IST, and yesterday IST.

        Prevents passes booked before midnight from returning 404 right after date rollover.
        """
        from datetime import datetime, timedelta
        from .engine import IST

        today = today_ist()
        yesterday = (datetime.now(IST) - timedelta(days=1)).strftime("%Y-%m-%d")
        candidates: List[str] = []
        for d in (preferred_date, today, yesterday):
            if d and d not in candidates:
                candidates.append(d)

        ref_norm = ref.strip().upper()
        for date_str in candidates:
            version, state = self.get_state(session_id, venue_id, date_ist=date_str)
            if version == 0:
                continue
            booking = next((b for b in state.get("bookings", []) if b["ref"] == ref_norm), None)
            if booking:
                return date_str, state, booking
        return None, None, None

    def _write_audit_item(self, pk: str, session_id: str, version: int, event_summary: str) -> None:
        sk = f"EVENT#{now_utc_iso()}#{version:06d}"
        item: Dict[str, Any] = {
            "pk": {"S": pk},
            "sk": {"S": sk},
            "version": {"N": str(version)},
            "summary": {"S": event_summary[:280]},
            "created_at": {"S": now_utc_iso()},
        }
        item.update(self._sandbox_ttl_attr(session_id))
        try:
            self.client.put_item(TableName=self.table_name, Item=item)
        except ClientError:
            pass

    def list_audit_items(
        self,
        session_id: str,
        venue_id: str,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        pk, _ = self.state_keys(session_id, venue_id)
        resp = self.client.query(
            TableName=self.table_name,
            KeyConditionExpression="pk = :pk AND begins_with(sk, :sk_prefix)",
            ExpressionAttributeValues={
                ":pk": {"S": pk},
                ":sk_prefix": {"S": "EVENT#"},
            },
            ScanIndexForward=False,
            Limit=limit,
        )
        return [
            {
                "sk": item.get("sk", {}).get("S", ""),
                "version": int(item.get("version", {}).get("N", "0")),
                "summary": item.get("summary", {}).get("S", ""),
                "created_at": item.get("created_at", {}).get("S", ""),
            }
            for item in resp.get("Items", [])
        ]

    def mutate(
        self,
        session_id: str,
        venue_id: str,
        fn: Callable[[Dict[str, Any]], T],
        max_retries: int = 16,
        audit_label: Optional[str] = None,
        date_ist: Optional[str] = None,
    ) -> Tuple[T, Dict[str, Any], MutationMeta]:
        """Atomic read-modify-conditional-write using exponential backoff + full jitter."""
        pk, sk = self.state_keys(session_id, venue_id, date_ist)
        started = time.perf_counter()
        conflicts = 0

        for attempt in range(max_retries):
            version, state = self.get_state(session_id, venue_id, date_ist)
            result = fn(state)
            if conflicts > 0:
                stats = state.setdefault("stats", {})
                stats["total_conflicts_handled"] = stats.get("total_conflicts_handled", 0) + conflicts

            new_version = version + 1
            item: Dict[str, Any] = {
                "pk": {"S": pk},
                "sk": {"S": sk},
                "version": {"N": str(new_version)},
                "payload": {"S": json.dumps(state, separators=(",", ":"))},
                "updated_at": {"S": now_utc_iso()},
            }
            item.update(self._sandbox_ttl_attr(session_id))

            kwargs: Dict[str, Any] = {
                "TableName": self.table_name,
                "Item": item,
                "ConditionExpression": "attribute_not_exists(pk)" if version == 0 else "#v = :v",
            }
            if version > 0:
                kwargs["ExpressionAttributeNames"] = {"#v": "version"}
                kwargs["ExpressionAttributeValues"] = {":v": {"N": str(version)}}

            try:
                self.client.put_item(**kwargs)
                elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
                if audit_label:
                    self._write_audit_item(pk, session_id, new_version, audit_label)
                return (
                    result,
                    state,
                    MutationMeta(
                        version=new_version,
                        retries=attempt,
                        conflicts=conflicts,
                        elapsed_ms=elapsed_ms,
                        pk=pk,
                        sk=sk,
                    ),
                )
            except ClientError as exc:
                code = exc.response.get("Error", {}).get("Code", "")
                if code != "ConditionalCheckFailedException":
                    raise
                conflicts += 1
                # Full jitter avoids synchronized retry storms when many requests collide.
                base_delay = min(0.25, 0.008 * (2 ** min(attempt, 5)))
                time.sleep(random.uniform(0.002, base_delay))

        raise ConcurrencyConflictError("Too many simultaneous updates on this window. Please try again.")

    def check_health(self) -> Dict[str, Any]:
        try:
            self.client.describe_table(TableName=self.table_name)
            return {"ok": True, "mode": self.mode, "mode_label": self.mode_label, "table": self.table_name}
        except Exception as exc:
            return {"ok": False, "mode": self.mode, "error": exc.__class__.__name__}
