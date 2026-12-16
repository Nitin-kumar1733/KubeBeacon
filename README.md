# KubeBeacon

A standalone portfolio prototype for Kubernetes incident ingestion and triage using FastAPI and SQLite. It accepts signed synthetic events, deduplicates deliveries, correlates repeated failures and produces rule-based diagnostic suggestions. No employer source, deployment configuration or history is included.

## Quick start

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export KUBEBEACON_SECRET="$(python -c 'import secrets; print(secrets.token_hex(32))')"
uvicorn kubebeacon.app:app --host 127.0.0.1 --port 8000
```

In another terminal with the same secret, run `python scripts/demo.py`. Open http://127.0.0.1:8000/docs to inspect the API. Run `pytest -q` for tests.

## Architecture

Synthetic producer -> HMAC-authenticated HTTP endpoint -> SQLite transaction -> event deduplication and incident aggregation.

The incident key is cluster/namespace/workload/reason. Diagnostic suggestions are deterministic, not verified root causes. The prototype has no live Kubernetes watcher, external notification delivery, multi-tenant authorization or LLM integration. Deploy behind an authenticated gateway before exposing it to other users. The incident listing requires the same shared secret via Bearer authentication.

## Roadmap

- Kubernetes watch adapter with scoped read-only permissions
- PostgreSQL persistence and transactional notification outbox
- Optional evidence-grounded LLM summaries
- Helm deployment and integration tests
