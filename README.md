# Smart Field Dispatch Router

A full-stack field service dispatch application that automatically assigns repair jobs to suitable technicians based on their skills, availability, proximity score, and scheduling conflicts.

## Project Overview

Smart Field Dispatch Router helps manage appliance repair requests by matching customers with available technicians. It provides automatic assignment, technician matching, manager alerts, and reconciliation reports through a web dashboard.

## Key Features

- **Repair Request Management:** Create repair requests for AC, refrigerator, washing machine, and microwave services.
- **Automatic Technician Assignment:** Matches technicians based on skills, availability, and proximity ranking.
- **Technician Matching:** Recommends suitable technicians using customer ZIP codes.
- **Conflict Detection:** Checks technician scheduling conflicts before assigning a job.
- **Duplicate Request Detection:** Identifies repeated requests to avoid storing duplicate jobs.
- **Manager Alerts:** Records alerts for requests that cannot be assigned.
- **Assignment Tracking:** Displays recorded technician assignments.
- **Reconciliation Reports:** Summarizes incoming requests, assignments, and unassigned requests.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, Vite, JavaScript |
| Backend | Python, FastAPI |
| Database | SQLite |
| API Testing | FastAPI Swagger UI |
| Backend Server | Uvicorn |

## Project Structure

```text
smart-field-dispatch-router/
│
├── app/
│   ├── main.py
│   ├── database.py
│   └── dispatcher.py
│
├── sql/
│   └── schema.sql
│
├── tests/
│   └── test_dispatch.py
│
├── dispatch.db
├── README.md
└── smart-field-dispatch-frontend/
    ├── src/
    │   ├── App.jsx
    │   ├── main.jsx
    │   └── styles.css
    ├── index.html
    ├── package.json
    └── vite.config.js
```

## Backend Setup

1. Open the backend project folder in VS Code.
2. Activate the virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

3. Initialize the database and insert the sample technician records:

```powershell
python -c "from app.database import init_db, seed_technicians; init_db(); seed_technicians()"
```

4. Start the FastAPI server:

```powershell
python -m uvicorn app.main:app --reload
```

Backend URL: `http://127.0.0.1:8000`

API documentation: `http://127.0.0.1:8000/docs`

## Frontend Setup

Open a second terminal and navigate to the frontend folder containing `package.json`.

Install dependencies:

```powershell
npm install
```

Start the development server:

```powershell
npm run dev
```

Open the local URL displayed by Vite, usually `http://localhost:5173`.

## Main API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Check API status |
| POST | `/jobs` | Create and dispatch a repair request |
| GET | `/jobs/{job_id}` | Retrieve a job |
| GET | `/technicians/match` | Find matching technicians |
| GET | `/assignments` | View assignments |
| GET | `/manager/alerts` | View manager alerts |
| GET | `/reports/reconciliation` | View reconciliation report |

## Dispatch Logic

1. Receive and validate the repair request.
2. Check whether the request is a duplicate.
3. Find technicians with the required skill who are available.
4. Rank matching technicians using the ZIP-code proximity score.
5. Check scheduling conflicts.
6. Assign the first suitable technician.
7. If no suitable technician is available, mark the job unassigned and create a manager alert.
8. Record the request outcome for reconciliation.

## Important Implementation Note

The project uses sample technician data and mock ZIP-code coordinates for proximity ranking. The proximity score is a demonstration mechanism and does not represent real GPS distance or live geographic routing.

## Future Improvements

- Integrate real maps and geographic distance calculations.
- Add user authentication and role-based access.
- Support live technician availability updates.
- Add notifications for technicians and managers.
- Deploy the application to a cloud platform.

## Conclusion

Smart Field Dispatch Router demonstrates how a full-stack application can automate field service job allocation, reduce manual dispatch effort, identify scheduling conflicts, and provide visibility through assignment tracking and reporting.