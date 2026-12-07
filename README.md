# Smart Field Dispatch Router

A Python-based dispatch system for an appliance repair service. It receives repair requests, identifies suitable technicians based on skills and simulated ZIP-code proximity, checks scheduling conflicts, and either assigns a technician or escalates the request to a manager.

## Problem Statement

The existing workflow relies on a manager manually reviewing approximately 50 incoming repair requests per day and assigning jobs to 10 technicians using spreadsheets and calendars.

This project demonstrates how that workflow can be supported by an automated dispatch API with persistent SQL records and clear exception handling.

## Features

- Receive appliance repair requests through a REST API.
- Maintain technician profiles, skills, ZIP codes, and availability.
- Match technicians based on required skills.
- Rank eligible technicians by simulated ZIP-code proximity.
- Use technician ID as a tie-breaker when proximity scores are equal.
- Prevent overlapping assignments for the same technician.
- Save jobs as `UNASSIGNED` and create manager alerts when no technician qualifies.
- Detect duplicate requests and link them to the original job.
- Record every incoming request in an incoming request ledger.
- Generate a reconciliation report for assigned, unassigned, and duplicate requests.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Application logic |
| FastAPI | REST API |
| Pydantic | Request validation |
| SQLite | Persistent SQL database |
| Pytest | Automated testing |
| FastAPI TestClient | API testing |
| VS Code | Development environment |

## Project Structure

```text
smart-field-dispatch-router/
│
├── app/
│   ├── __init__.py
│   ├── database.py
│   ├── dispatcher.py
│   └── main.py
│
├── tests/
│   └── test_dispatch.py
│
├── docs/
│
├── .gitignore
├── requirements.txt
└── README.md
```

## Setup Instructions

### 1. Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd smart-field-dispatch-router
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Initialize the database

```bash
python -m app.database
```

This creates the required database tables and inserts 10 mock technicians.

### 5. Start the API

```bash
uvicorn app.main:app --reload
```

Open the interactive API documentation:

http://127.0.0.1:8000/docs

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | API health message |
| POST | `/jobs` | Receive and dispatch a repair request |
| GET | `/jobs/{job_id}` | Retrieve a job |
| GET | `/technicians/match` | Find eligible technicians |
| GET | `/manager/alerts` | View open manager alerts |
| GET | `/assignments` | View technician assignments |
| GET | `/reports/reconciliation` | View incoming request outcomes |

## Sample Request

`POST /jobs`

```json
{
  "customer_name": "Customer A",
  "issue_type": "AC",
  "zip_code": "500032",
  "scheduled_start": "2026-12-12T10:00:00",
  "scheduled_end": "2026-12-12T11:00:00"
}
```

Supported issue types:

- AC
- REFRIGERATOR
- WASHING_MACHINE
- MICROWAVE

## Dispatch Logic

1. Receive and validate the incoming request.
2. Check whether an identical request already exists.
3. If duplicate, record it in the incoming request ledger and link it to the original job.
4. Otherwise, create a new job.
5. Find technicians who have the required skill and are marked available.
6. Calculate simulated proximity scores and rank candidates.
7. Check existing assignments for overlapping time slots.
8. Assign the first eligible technician.
9. If no technician qualifies, mark the job `UNASSIGNED` and create a manager alert.
10. Record the final request outcome in the incoming request ledger.

### Tie-break Rule

Technicians are sorted by:

1. Lowest proximity score.
2. Lowest technician ID when proximity scores are equal.

### Proximity Assumption

The ZIP-code coordinate mapping is simulated mock data. Euclidean distance is used for ranking candidates. It does not represent actual road distance, travel time, or live technician location.

A production implementation could integrate a geocoding and routing service.

## Database Design

The SQLite database contains the following tables:

| Table | Purpose |
|---|---|
| `technicians` | Technician profiles and availability |
| `technician_skills` | Technician-to-skill mapping |
| `jobs` | Repair job records and statuses |
| `assignments` | Technician-to-job assignments |
| `manager_alerts` | Jobs requiring manager intervention |
| `incoming_requests` | Ledger of all incoming requests and outcomes |

The `incoming_requests` table records `ASSIGNED`, `UNASSIGNED`, and `DUPLICATE` outcomes. Duplicate entries reference the original job instead of creating another job.

## Reconciliation

The endpoint `/reports/reconciliation` reports:

- Total incoming requests.
- Assigned requests.
- Unassigned requests.
- Stored duplicate requests.
- Total reconciled requests.
- Reconciliation status.

A request is considered reconciled when it has one of the three recorded final outcomes.

## Running Automated Tests

Run:

```bash
python -m pytest -v
```

The current test suite contains six tests covering:

1. Successful technician assignment.
2. No matching technician.
3. Manager alert creation.
4. Prevention of overlapping assignments.
5. Duplicate request detection.
6. Duplicate request logging and original-job linking.

Latest local test result: **6 passed**.

## Limitations and Assumptions

- All technician and customer information is mock data.
- ZIP-code coordinates are simulated.
- Technician availability is represented by a Boolean field; actual calendar synchronization is not implemented.
- Scheduling conflict checks use existing assignment time intervals.
- The system is a demonstration prototype, not a production dispatch platform.

---

# Engineering & AI Log

## 1. Tools Used and Their Purpose

| Tool | How it was used |
|---|---|
| Python | Implementing dispatch and database logic |
| FastAPI | Building API endpoints |
| SQLite | Storing technicians, jobs, assignments, alerts, and request outcomes |
| Pytest | Testing dispatch scenarios |
| VS Code | Writing and debugging code |
| ChatGPT | Assisting with implementation planning, code suggestions, debugging, and test design |

## 2. AI-Generated Contributions

AI assistance was used for:

- Planning the database schema and API structure.
- Drafting technician matching and dispatch logic.
- Suggesting transaction handling for competing requests.
- Designing duplicate detection and request reconciliation.
- Generating test scenarios for normal and exceptional cases.
- Debugging Python indentation and control-flow errors.
- Preparing documentation and test explanations.

All generated code was reviewed, integrated, and tested in the local project.

## 3. AI-Generated Approach Rejected or Revised

An initial AI-generated reconciliation approach counted jobs by status and hardcoded the duplicate request count to zero.

This was not sufficient because duplicate requests were returned to the caller but were not independently persisted. It could not demonstrate that every incoming request had a recorded outcome.

The approach was revised by introducing an `incoming_requests` table. Every incoming request is now logged, and duplicate requests link to their original job.

## 4. Design Decision and Alternatives

**Decision:** Store technician skills in a separate `technician_skills` table instead of storing multiple skills in a single text field.

**Reason:** A separate table supports normalized data, simpler skill matching, and easier future extension.

**Alternative considered:** Store skills as comma-separated text in the technicians table. This would make filtering and maintaining individual skills less reliable.

**Decision:** Use SQLite transactions with `BEGIN IMMEDIATE` for dispatch operations.

**Reason:** This serializes competing database writes and helps prevent two requests from claiming the same technician for overlapping bookings.

**Alternative considered:** Use a production database with stronger concurrent transaction support, such as PostgreSQL.

## 5. Hardest Bug and How It Was Verified

**Bug:** A duplicate-handling block had incorrect indentation. The duplicate response was returned even when no duplicate existed, causing:

```text
'NoneType' object is not subscriptable
```

There was also an indentation issue that prevented assigned requests from being recorded in the incoming request ledger.

**Fix:** Corrected the conditional block and moved request logging outside the assigned/unassigned branch so both outcomes are recorded.

**Verification:**

- Submitted a normal request and confirmed `ASSIGNED`.
- Submitted a no-match request and confirmed `UNASSIGNED`.
- Resubmitted an identical request and confirmed `DUPLICATE`.
- Verified that both original and duplicate requests were logged.
- Verified that the duplicate referenced the original job and did not create another job.
- Added an automated test for duplicate logging and original-job linking.

Latest automated test result: **6 passed**.

---

## Project Status

This project is a working prototype demonstrating automated technician matching, scheduling conflict checks, manager escalation, duplicate detection, SQL persistence, and request reconciliation.

All demonstration customer and technician records are mock data.