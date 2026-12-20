import os
from app.dispatcher import find_technicians, dispatch_job
from datetime import datetime
from typing import Literal

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

from app.database import init_db, seed_technicians, get_connection

app = FastAPI(
    title="Smart Field Dispatch Router",
    description="API for receiving appliance repair requests",
    version="1.0.0"
)
# Allow the frontend to communicate with the backend
allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "FRONTEND_URL",
        "http://localhost:5173"
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Accepted appliance repair categories
IssueType = Literal[
    "AC",
    "REFRIGERATOR",
    "WASHING_MACHINE",
    "MICROWAVE"
]


# Input format for a new repair request
class JobRequest(BaseModel):
    customer_name: str = Field(min_length=2, max_length=100)
    issue_type: IssueType
    zip_code: str = Field(pattern=r"^\d{6}$")
    scheduled_start: datetime
    scheduled_end: datetime

    @field_validator("scheduled_end")
    @classmethod
    def validate_end_time(cls, value, info):
        start = info.data.get("scheduled_start")

        if start is not None and value <= start:
            raise ValueError("End time must be after start time")

        return value


# Create database tables when the application starts
@app.on_event("startup")
def startup_event():
    init_db()
    seed_technicians()


# Welcome endpoint
@app.get("/")
def home():
    return {
        "message": "Smart Field Dispatch Router API is running"
    }

# Receive and save a repair request
@app.post("/jobs", status_code=status.HTTP_201_CREATED)
def create_job(job: JobRequest):

    try:
        result = dispatch_job(job)
        return result

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Dispatch failed: {str(error)}"
        )

# Retrieve one repair request by its ID
@app.get("/jobs/{job_id}")
def get_job(job_id: int):

    conn = get_connection()

    try:
        job = conn.execute(
            "SELECT * FROM jobs WHERE id = ?",
            (job_id,)
        ).fetchone()

        if job is None:
            raise HTTPException(
                status_code=404,
                detail="Repair request not found"
            )

        return dict(job)

    finally:
        conn.close()

@app.get("/technicians/match")
def match_technicians(
    issue_type: IssueType,
    zip_code: str
):
    if len(zip_code) != 6 or not zip_code.isdigit():
        raise HTTPException(
            status_code=400,
            detail="ZIP code must contain exactly 6 digits"
        )

    candidates = find_technicians(issue_type, zip_code)

    return {
        "issue_type": issue_type,
        "customer_zip_code": zip_code,
        "total_matches": len(candidates),
        "tie_break_rule": "Lower technician ID wins when proximity scores are equal",
        "technicians": candidates
    }


@app.get("/manager/alerts")
def get_manager_alerts():

    conn = get_connection()

    try:
        rows = conn.execute(
            """
            SELECT
                id,
                job_id,
                reason,
                status,
                created_at
            FROM manager_alerts
            WHERE status = 'OPEN'
            ORDER BY id
            """
        ).fetchall()

        return {
            "total_alerts": len(rows),
            "alerts": [dict(row) for row in rows]
        }

    finally:
        conn.close()


@app.get("/assignments")
def get_assignments():

    conn = get_connection()

    try:
        rows = conn.execute(
            """
            SELECT
                a.id AS assignment_id,
                a.job_id,
                a.technician_id,
                t.name AS technician_name,
                j.issue_type,
                j.zip_code,
                j.scheduled_start,
                j.scheduled_end
            FROM assignments a
            JOIN technicians t
                ON t.id = a.technician_id
            JOIN jobs j
                ON j.id = a.job_id
            ORDER BY a.id
            """
        ).fetchall()

        return {
            "total_assignments": len(rows),
            "assignments": [dict(row) for row in rows]
        }

    finally:
        conn.close()


@app.get("/reports/reconciliation")
def get_reconciliation_report():
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT outcome, COUNT(*) AS total
            FROM incoming_requests
            GROUP BY outcome
        """).fetchall()

        counts = {row["outcome"]: row["total"] for row in rows}

        total_requests = sum(counts.values())
        assigned = counts.get("ASSIGNED", 0)
        unassigned = counts.get("UNASSIGNED", 0)
        duplicates = counts.get("DUPLICATE", 0)

        reconciled = assigned + unassigned + duplicates

        return {
            "total_requests": total_requests,
            "assigned": assigned,
            "unassigned": unassigned,
            "duplicate_requests_stored": duplicates,
            "reconciled_requests": reconciled,
            "reconciliation_check": (
                "PASSED" if reconciled == total_requests else "NEEDS_REVIEW"
            ),
            "note": (
                "Every incoming request is recorded. Duplicate requests "
                "are linked to their original job."
            )
        }

    finally:
        conn.close()