from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.db import Base, build_engine
from app.main import app


def _reset_sqlite(tmp_path) -> TestClient:
    from sqlalchemy.orm import sessionmaker
    import app.db as db_mod

    engine = build_engine(f"sqlite:///{tmp_path / 'nf_test.db'}")
    db_mod.engine = engine
    db_mod.SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        s = db_mod.SessionLocal()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[db_mod.get_db] = override_get_db
    return TestClient(app)


def test_authenticated_crud_and_retry_dlq_state_persistence(tmp_path) -> None:
    client = _reset_sqlite(tmp_path)
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "aditi@example.com", "password": "strongpassword123", "full_name": "Aditi Verma"},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Schema validation: delayed reminder without run_at must fail with 422
    bad = client.post(
        "/api/v1/reminders",
        headers=headers,
        json={"title": "Bad Reminder", "channel": "email", "recipient": "a@b.com", "schedule_type": "delayed"},
    )
    assert bad.status_code == 422

    # Valid delayed reminder
    run_at = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()
    created = client.post(
        "/api/v1/reminders",
        headers=headers,
        json={
            "title": "Submit internship report",
            "channel": "email",
            "recipient": "aditi@example.com",
            "payload_json": {"priority": "high"},
            "schedule_type": "delayed",
            "run_at": run_at,
            "max_attempts": 3,
        },
    )
    assert created.status_code == 201
    rem_id = created.json()["id"]

    # Record exponential retry then DLQ failure transition
    r1 = client.post(
        f"/api/v1/reminders/{rem_id}/executions",
        headers=headers,
        json={
            "bull_job_id": "nf_job_1",
            "attempt_number": 1,
            "state": "RETRYING",
            "next_retry_delay_ms": 2000,
            "error_message": "SMTP 421 temporary failure",
        },
    )
    assert r1.status_code == 201

    r2 = client.post(
        f"/api/v1/reminders/{rem_id}/executions",
        headers=headers,
        json={
            "bull_job_id": "nf_job_1",
            "attempt_number": 3,
            "state": "DLQ_FAILED",
            "error_message": "Max attempts exhausted; routed to DLQ",
        },
    )
    assert r2.status_code == 201

    execs = client.get(f"/api/v1/reminders/{rem_id}/executions", headers=headers)
    assert execs.status_code == 200
    states = [e["state"] for e in execs.json()]
    assert states == ["QUEUED", "RETRYING", "DLQ_FAILED"]

    # Update & delete CRUD
    upd = client.patch(
        f"/api/v1/reminders/{rem_id}",
        headers=headers,
        json={"title": "Updated reminder title"},
    )
    assert upd.status_code == 200
    assert upd.json()["title"] == "Updated reminder title"

    dl = client.delete(f"/api/v1/reminders/{rem_id}", headers=headers)
    assert dl.status_code == 204
