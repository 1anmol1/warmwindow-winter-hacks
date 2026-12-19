"""Local-only DynamoDB protocol subset backed by SQLite.

IMPORTANT: This is NOT AWS DynamoDB, NOT official DynamoDB Local, and NOT a full emulator.
It supports only the signed Boto3 DynamoDB operations used by WarmWindow:
  - CreateTable / DescribeTable (no-op / table metadata check)
  - GetItem (composite key pk + sk)
  - PutItem with ConditionExpression (attribute_not_exists(pk) or #v = :v)
  - Query (by pk with optional sk begins_with)
  - DeleteItem (by pk + sk)

Optimistic concurrency is enforced inside an atomic SQLite BEGIN IMMEDIATE transaction.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict


def _init_db(path: str) -> None:
    with closing(sqlite3.connect(path, timeout=15)) as conn, conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS items (
                pk TEXT NOT NULL,
                sk TEXT NOT NULL,
                version INTEGER NOT NULL DEFAULT 0,
                item TEXT NOT NULL,
                PRIMARY KEY (pk, sk)
            )
            """
        )


def start(path: str) -> ThreadingHTTPServer:
    _init_db(path)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: Any) -> None:
            pass

        def _reply(self, code: int, obj: Dict[str, Any]) -> None:
            data = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/x-amz-json-1.0")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self) -> None:
            try:
                target = self.headers.get("X-Amz-Target", "")
                op = target.split(".")[-1]
                length = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(length)) if length else {}

                if op == "DescribeTable":
                    return self._reply(
                        200,
                        {
                            "Table": {
                                "TableName": payload.get("TableName", "warmwindow"),
                                "TableStatus": "ACTIVE",
                            }
                        },
                    )

                if op == "CreateTable":
                    return self._reply(
                        200,
                        {
                            "TableDescription": {
                                "TableName": payload.get("TableName", "warmwindow"),
                                "TableStatus": "ACTIVE",
                            }
                        },
                    )

                if op == "GetItem":
                    pk = payload["Key"]["pk"]["S"]
                    sk = payload["Key"].get("sk", {}).get("S", "STATE")
                    with closing(sqlite3.connect(path, timeout=15)) as conn, conn:
                        row = conn.execute(
                            "SELECT item FROM items WHERE pk = ? AND sk = ?",
                            (pk, sk),
                        ).fetchone()
                    return self._reply(200, {"Item": json.loads(row[0])} if row else {})

                if op == "PutItem":
                    item = payload["Item"]
                    pk = item["pk"]["S"]
                    sk = item.get("sk", {}).get("S", "STATE")
                    version = int(item.get("version", {}).get("N", "0"))
                    cond = payload.get("ConditionExpression", "")

                    with closing(sqlite3.connect(path, timeout=15)) as conn, conn:
                        conn.execute("BEGIN IMMEDIATE")
                        row = conn.execute(
                            "SELECT version FROM items WHERE pk = ? AND sk = ?",
                            (pk, sk),
                        ).fetchone()
                        if cond == "attribute_not_exists(pk)":
                            ok = row is None
                        elif "#v = :v" in cond:
                            expected = int(payload["ExpressionAttributeValues"][":v"]["N"])
                            ok = row is not None and row[0] == expected
                        elif not cond:
                            ok = True
                        else:
                            return self._reply(
                                400,
                                {
                                    "__type": "ValidationException",
                                    "message": f"Unsupported local ConditionExpression: {cond}",
                                },
                            )
                        if not ok:
                            return self._reply(
                                400,
                                {
                                    "__type": "com.amazonaws.dynamodb.v20120810#ConditionalCheckFailedException",
                                    "message": "The conditional request failed (version changed)",
                                },
                            )
                        conn.execute(
                            "INSERT OR REPLACE INTO items (pk, sk, version, item) VALUES (?, ?, ?, ?)",
                            (pk, sk, version, json.dumps(item)),
                        )
                    return self._reply(200, {})

                if op == "Query":
                    expr_vals = payload.get("ExpressionAttributeValues", {})
                    pk = expr_vals.get(":pk", {}).get("S", "")
                    sk_prefix = expr_vals.get(":sk_prefix", {}).get("S")
                    limit = int(payload.get("Limit", 50))
                    scan_forward = bool(payload.get("ScanIndexForward", True))
                    order = "ASC" if scan_forward else "DESC"
                    with closing(sqlite3.connect(path, timeout=15)) as conn, conn:
                        if sk_prefix is not None:
                            rows = conn.execute(
                                f"SELECT item FROM items WHERE pk = ? AND sk LIKE ? ORDER BY sk {order} LIMIT ?",
                                (pk, sk_prefix + "%", limit),
                            ).fetchall()
                        else:
                            rows = conn.execute(
                                f"SELECT item FROM items WHERE pk = ? ORDER BY sk {order} LIMIT ?",
                                (pk, limit),
                            ).fetchall()
                    return self._reply(200, {"Items": [json.loads(r[0]) for r in rows]})

                if op == "DeleteItem":
                    pk = payload["Key"]["pk"]["S"]
                    sk = payload["Key"].get("sk", {}).get("S", "STATE")
                    with closing(sqlite3.connect(path, timeout=15)) as conn, conn:
                        conn.execute("DELETE FROM items WHERE pk = ? AND sk = ?", (pk, sk))
                    return self._reply(200, {})

                return self._reply(
                    400,
                    {
                        "__type": "UnknownOperationException",
                        "message": f"Unsupported local operation: {op}",
                    },
                )
            except Exception as exc:
                return self._reply(
                    500,
                    {"__type": "InternalServerError", "message": str(exc)},
                )

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
