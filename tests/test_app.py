import hashlib
import hmac
import json

from fastapi.testclient import TestClient
from kubebeacon.app import create_app

SECRET = "test-secret-" * 4


def test_ingestion(tmp_path):
    client = TestClient(create_app(str(tmp_path / "test.db"), SECRET))
    event = {"event_id": "1", "cluster": "demo", "namespace": "test",
             "workload": "api", "reason": "OOMKilled"}

    def send(payload):
        body = json.dumps(payload).encode()
        signature = hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()
        return client.post("/events", content=body, headers={"X-Signature": signature})

    assert client.post("/events", json=event).status_code == 401
    assert send(event).json()["status"] == "accepted"
    assert send(event).json()["status"] == "duplicate"
    assert send({**event, "reason": "FailedScheduling"}).status_code == 409
    assert send({**event, "event_id": "2"}).json()["status"] == "accepted"
    assert client.get("/incidents").status_code == 401
    rows = client.get("/incidents", headers={"Authorization": f"Bearer {SECRET}"}).json()
    assert len(rows) == 1
    assert rows[0]["count"] == 2
