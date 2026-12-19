"""Boto3 DynamoDB persistence layer with optimistic concurrency control.

Uses the exact same Boto3 DynamoDB client calls across:
  1. Amazon DynamoDB (real AWS cloud service)
  2. Official AWS DynamoDB Local (Java jar)
  3. Custom local SQLite-backed DynamoDB protocol adapter (zero-setup dev mode)

Partition/Sort Key Design:
  - State record: pk = "SESSION#<session_id>#VENUE#<venue_id>", sk = "DATE#<YYYY-MM-DD>"
  - Audit record: pk = "SESSION#<session_id>#VENUE#<venue_id>", sk = "EVENT#<iso_ts>#<seq>"
"""
from __future__ import annotations

import json
import random
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple, TypeVar

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from .engine import now_utc_iso, seed_state, today_ist

T = TypeVar("T")

MODE_LABELS = {
    "dynamodb": "AWS DynamoDB (Cloud)",
    "dynamodb_local": "AWS DynamoDB Local (Official JAR via Boto3)",
    "local_adapter": "Boto3 SDK + Custom Local SQLite Adapter (NOT AWS Cloud)",
}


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
    ) -> None:
        self.table_name = table_name or "warmwindow-winter-hacks"
        self.mode = mode
        self.endpoint_url = endpoint_url
        self.region_name = region_name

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
                # Alphanumeric dummy credentials per AWS DynamoDB Local docs (hyphens fail validation in DynamoDB Local 3.x)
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

    def ensure_table(self) -> None:
        """Create the composite-key DynamoDB table if it doesn't exist (for DynamoDB Local / adapter)."""
        try:
            self.client.describe_table(TableName=self.table_name)
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code != "ResourceNotFoundException":
                raise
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

    def _write_audit_item(self, pk: str, version: int, event_summary: str) -> None:
        """Best-effort append-only audit item inside the same partition key."""
        sk = f"EVENT#{now_utc_iso()}#{version:06d}"
        try:
            self.client.put_item(
                TableName=self.table_name,
                Item={
                    "pk": {"S": pk},
                    "sk": {"S": sk},
                    "version": {"N": str(version)},
                    "summary": {"S": event_summary[:280]},
                    "created_at": {"S": now_utc_iso()},
                },
            )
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
        out: List[Dict[str, Any]] = []
        for item in resp.get("Items", []):
            out.append({
                "sk": item.get("sk", {}).get("S", ""),
                "version": int(item.get("version", {}).get("N", "0")),
                "summary": item.get("summary", {}).get("S", ""),
                "created_at": item.get("created_at", {}).get("S", ""),
            })
        return out

    def mutate(
        self,
        session_id: str,
        venue_id: str,
        fn: Callable[[Dict[str, Any]], T],
        max_retries: int = 16,
        audit_label: Optional[str] = None,
        date_ist: Optional[str] = None,
    ) -> Tuple[T, Dict[str, Any], MutationMeta]:
        """Run an atomic read-modify-conditional-write with exponential backoff + jitter."""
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
            payload_json = json.dumps(state, separators=(",", ":"))
            kwargs: Dict[str, Any] = {
                "TableName": self.table_name,
                "Item": {
                    "pk": {"S": pk},
                    "sk": {"S": sk},
                    "version": {"N": str(new_version)},
                    "payload": {"S": payload_json},
                    "updated_at": {"S": now_utc_iso()},
                },
                "ConditionExpression": "attribute_not_exists(pk)" if version == 0 else "#v = :v",
            }
            if version > 0:
                kwargs["ExpressionAttributeNames"] = {"#v": "version"}
                kwargs["ExpressionAttributeValues"] = {":v": {"N": str(version)}}

            try:
                self.client.put_item(**kwargs)
                elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
                if audit_label:
                    self._write_audit_item(pk, new_version, audit_label)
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
                # Bounded exponential backoff with full jitter to avoid retry storms
                base_delay = min(0.25, 0.008 * (2 ** min(attempt, 5)))
                time.sleep(random.uniform(0.002, base_delay))

        raise ConcurrencyConflictError("High contention on this venue window. Please try again.")

    def check_health(self) -> Dict[str, Any]:
        try:
            self.client.describe_table(TableName=self.table_name)
            return {"ok": True, "mode": self.mode, "mode_label": self.mode_label, "table": self.table_name}
        except Exception as exc:
            return {"ok": False, "mode": self.mode, "error": exc.__class__.__name__}
