import hashlib
import hmac
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field, ValidationError


class Event(BaseModel):
    event_id: str = Field(min_length=1, max_length=128)
    cluster: str = Field(min_length=1, max_length=128)
    namespace: str = Field(min_length=1, max_length=128)
    workload: str = Field(min_length=1, max_length=128)
    reason: str = Field(min_length=1, max_length=128)


def advice(reason: str) -> str:
    return {
        "CrashLoopBackOff": "Inspect previous container logs and exit codes.",
        "OOMKilled": "Review memory limits and observed consumption.",
        "FailedScheduling": "Inspect node capacity, constraints and scheduler events.",
        "ImagePullBackOff": "Check image reference and registry access.",
    }.get(reason, "Review workload events and container logs.")


def create_app(db_path: str | None = None, secret: str | None = None) -> FastAPI:
    api = FastAPI(title="KubeBeacon")
    path = db_path or os.getenv("KUBEBEACON_DB", "kubebeacon.db")

    @contextmanager
    def database():
        conn = sqlite3.connect(path, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def key():
        value = secret or os.getenv("KUBEBEACON_SECRET")
        if not value or len(value) < 32:
            raise HTTPException(503, "Signing secret not configured")
        return value.encode()

    def schema(conn):
        conn.execute("CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY, digest TEXT NOT NULL)")
        conn.execute("""CREATE TABLE IF NOT EXISTS incidents (
            cluster TEXT, namespace TEXT, workload TEXT, reason TEXT,
            count INTEGER NOT NULL, suggestion TEXT NOT NULL,
            PRIMARY KEY(cluster, namespace, workload, reason))""")

    @api.get("/health")
    def health():
        return {"status": "ok"}

    @api.post("/events")
    async def ingest(request: Request):
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > 65536:
                raise HTTPException(413, "Event too large")
        signature = request.headers.get("X-Signature", "")
        expected = hmac.new(key(), body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, signature):
            raise HTTPException(401, "Invalid signature")
        try:
            event = Event.model_validate_json(body)
        except ValidationError:
            raise HTTPException(422, "Invalid event")
        digest = hashlib.sha256(json.dumps(event.model_dump(), sort_keys=True).encode()).hexdigest()
        with database() as conn:
            schema(conn)
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute("SELECT digest FROM events WHERE id=?", (event.event_id,)).fetchone()
            if existing:
                if existing["digest"] != digest:
                    raise HTTPException(409, "Event ID already used for different data")
                return {"status": "duplicate"}
            conn.execute("INSERT INTO events VALUES (?, ?)", (event.event_id, digest))
            conn.execute("""INSERT INTO incidents VALUES (?, ?, ?, ?, 1, ?)
                ON CONFLICT(cluster, namespace, workload, reason)
                DO UPDATE SET count=count+1""",
                (event.cluster, event.namespace, event.workload, event.reason, advice(event.reason)))
        return {"status": "accepted"}

    @api.get("/incidents")
    def incidents(request: Request):
        expected = b"Bearer " + key()
        if not hmac.compare_digest(expected, request.headers.get("Authorization", "").encode()):
            raise HTTPException(401, "Unauthorized")
        with database() as conn:
            schema(conn)
            return [dict(row) for row in conn.execute("SELECT * FROM incidents ORDER BY count DESC LIMIT 100")]

    return api


app = create_app()
