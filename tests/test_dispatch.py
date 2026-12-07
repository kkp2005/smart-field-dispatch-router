import os
from pathlib import Path

from fastapi.testclient import TestClient

# Configure a separate database for automated tests
BASE_DIR = Path(__file__).resolve().parent.parent
TEST_DB_PATH = BASE_DIR / "test_dispatch.db"

# This file is dedicated to testing, so start with a clean test database
if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()

os.environ["DISPATCH_DB_PATH"] = str(TEST_DB_PATH)

from app.database import init_db, seed_technicians, get_connection
from app.main import app

# Create test tables and insert mock technicians
init_db()
seed_technicians()

client = TestClient(app)

def test_create_job_assigns_technician():
    response = client.post(
        "/jobs",
        json={
            "customer_name": "Test Customer A",
            "issue_type": "AC",
            "zip_code": "500032",
            "scheduled_start": "2026-12-20T10:00:00",
            "scheduled_end": "2026-12-20T11:00:00"
        }
    )

    assert response.status_code == 201

    data = response.json()

    assert data["status"] == "ASSIGNED"
    assert data["technician_name"] is not None


def test_no_match_creates_unassigned_job():
    response = client.post(
        "/jobs",
        json={
            "customer_name": "Test Customer B",
            "issue_type": "AC",
            "zip_code": "999999",
            "scheduled_start": "2026-12-21T10:00:00",
            "scheduled_end": "2026-12-21T11:00:00"
        }
    )

    assert response.status_code == 201

    data = response.json()

    assert data["status"] == "UNASSIGNED"
    assert data["job_id"] is not None
    assert "technician_name" not in data


def test_manager_alert_is_created():
    response = client.post(
        "/jobs",
        json={
            "customer_name": "Test Customer C",
            "issue_type": "AC",
            "zip_code": "999999",
            "scheduled_start": "2026-12-22T10:00:00",
            "scheduled_end": "2026-12-22T11:00:00"
        }
    )

    assert response.status_code == 201

    alerts_response = client.get("/manager/alerts")

    assert alerts_response.status_code == 200

    alerts = alerts_response.json()["alerts"]

    assert any(
        alert["job_id"] == response.json()["job_id"]
        for alert in alerts
    )


def test_overlapping_jobs_do_not_use_same_technician():
    first_response = client.post(
        "/jobs",
        json={
            "customer_name": "Overlap Customer A",
            "issue_type": "AC",
            "zip_code": "500032",
            "scheduled_start": "2026-12-25T10:00:00",
            "scheduled_end": "2026-12-25T11:00:00"
        }
    )

    second_response = client.post(
        "/jobs",
        json={
            "customer_name": "Overlap Customer B",
            "issue_type": "AC",
            "zip_code": "500032",
            "scheduled_start": "2026-12-25T10:30:00",
            "scheduled_end": "2026-12-25T11:30:00"
        }
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 201

    first_job = first_response.json()
    second_job = second_response.json()

    assert first_job["status"] == "ASSIGNED"

    if second_job["status"] == "ASSIGNED":
        assert (
            first_job["technician_id"]
            != second_job["technician_id"]
        )
    else:
        assert second_job["status"] == "UNASSIGNED"

def test_duplicate_request_does_not_create_new_job():
    request_data = {
        "customer_name": "Duplicate Test Customer",
        "issue_type": "AC",
        "zip_code": "500032",
        "scheduled_start": "2026-12-26T10:00:00",
        "scheduled_end": "2026-12-26T11:00:00"
    }

    first_response = client.post("/jobs", json=request_data)
    second_response = client.post("/jobs", json=request_data)

    assert first_response.status_code == 201
    assert second_response.status_code == 201

    first_job = first_response.json()
    second_job = second_response.json()

    assert first_job["status"] == "ASSIGNED"
    assert second_job["status"] == "DUPLICATE"

    assert (
        first_job["job_id"]
        == second_job["duplicate_of_job_id"]
    )

    assert first_job["job_id"] == second_job["job_id"]


def test_duplicate_request_is_recorded_in_ledger():
    payload = {
        "customer_name": "Ledger Duplicate Test",
        "issue_type": "AC",
        "zip_code": "500032",
        "scheduled_start": "2027-01-15T10:00:00",
        "scheduled_end": "2027-01-15T11:00:00"
    }

    # Submit the original request
    first = client.post("/jobs", json=payload)
    assert first.status_code == 201
    assert first.json()["status"] == "ASSIGNED"

    # Submit the exact same request again
    second = client.post("/jobs", json=payload)
    assert second.status_code == 201
    assert second.json()["status"] == "DUPLICATE"

    # Verify both incoming requests were recorded
    conn = get_connection()

    try:
        rows = conn.execute("""
            SELECT outcome, job_id, duplicate_of_job_id
            FROM incoming_requests
            WHERE customer_name = ?
            ORDER BY id
        """, ("Ledger Duplicate Test",)).fetchall()

        jobs = conn.execute("""
            SELECT COUNT(*) AS total
            FROM jobs
            WHERE customer_name = ?
        """, ("Ledger Duplicate Test",)).fetchone()

        assert len(rows) == 2
        assert rows[0]["outcome"] == "ASSIGNED"
        assert rows[1]["outcome"] == "DUPLICATE"
        assert rows[0]["job_id"] == rows[1]["job_id"]
        assert rows[1]["duplicate_of_job_id"] == rows[0]["job_id"]
        assert jobs["total"] == 1

    finally:
        conn.close()
