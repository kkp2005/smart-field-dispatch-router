from math import sqrt

from app.database import get_connection


# Mock service-area coordinates.
# These are fictional grid coordinates, NOT real GPS coordinates.
# They allow us to demonstrate ZIP-code proximity ranking.
ZIP_COORDINATES = {
    "500032": (0, 0),
    "500034": (1, 0),
    "500081": (4, 1),
    "500084": (5, 2),
    "500090": (7, 3),
    "500072": (3, 2),
    "500016": (2, 4),
    "500003": (6, 5),
    "500018": (1, 5),
    "500029": (2, 1)
}


def calculate_proximity(customer_zip, technician_zip):
    """
    Calculate straight-line distance using mock coordinates.

    A smaller score means the technician is closer
    within our simulated service area.
    """

    customer_location = ZIP_COORDINATES.get(customer_zip)
    technician_location = ZIP_COORDINATES.get(technician_zip)

    if customer_location is None or technician_location is None:
        return None

    x1, y1 = customer_location
    x2, y2 = technician_location

    distance = sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)

    return round(distance, 2)



def find_technicians(issue_type, customer_zip):
    """Find and rank skilled, available technicians."""

    conn = get_connection()

    try:
        rows = conn.execute(
            """
            SELECT t.id, t.name, t.zip_code, s.skill
            FROM technicians t
            JOIN technician_skills s
                ON t.id = s.technician_id
            WHERE s.skill = ?
              AND t.is_available = 1
            """,
            (issue_type,)
        ).fetchall()

        candidates = []

        for row in rows:
            distance = calculate_proximity(
                customer_zip,
                row["zip_code"]
            )

            if distance is None:
                continue

            candidates.append({
                "technician_id": row["id"],
                "name": row["name"],
                "zip_code": row["zip_code"],
                "skill": row["skill"],
                "proximity_score": distance
            })

        candidates.sort(
            key=lambda item: (
                item["proximity_score"],
                item["technician_id"]
            )
        )

        return candidates

    finally:
        conn.close()



def dispatch_job(job):
    """Save a request and assign a suitable technician."""

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        duplicate = conn.execute("""
            SELECT id, status
            FROM jobs
            WHERE LOWER(TRIM(customer_name)) = LOWER(TRIM(?))
              AND issue_type = ?
              AND zip_code = ?
              AND scheduled_start = ?
              AND scheduled_end = ?
            LIMIT 1
        """, (
            job.customer_name,
            job.issue_type,
            job.zip_code,
            job.scheduled_start.isoformat(),
            job.scheduled_end.isoformat()
        )).fetchone()

        # Handle duplicate requests
        if duplicate is not None:
            conn.execute("""
                INSERT INTO incoming_requests (
                    customer_name, issue_type, zip_code,
                    scheduled_start, scheduled_end,
                    outcome, job_id, duplicate_of_job_id
                ) VALUES (?, ?, ?, ?, ?, 'DUPLICATE', ?, ?)
            """, (
                job.customer_name,
                job.issue_type,
                job.zip_code,
                job.scheduled_start.isoformat(),
                job.scheduled_end.isoformat(),
                duplicate["id"],
                duplicate["id"]
            ))

            conn.commit()

            return {
                "job_id": duplicate["id"],
                "status": "DUPLICATE",
                "duplicate_of_job_id": duplicate["id"],
                "original_status": duplicate["status"],
                "message": "Duplicate request detected and recorded."
            }

        # Create a new job
        cursor = conn.execute("""
            INSERT INTO jobs (
                customer_name, issue_type, zip_code,
                scheduled_start, scheduled_end, status
            ) VALUES (?, ?, ?, ?, ?, 'PENDING')
        """, (
            job.customer_name,
            job.issue_type,
            job.zip_code,
            job.scheduled_start.isoformat(),
            job.scheduled_end.isoformat()
        ))

        job_id = cursor.lastrowid

        # Find skilled and available technicians
        candidates = conn.execute("""
            SELECT t.id, t.name, t.zip_code
            FROM technicians t
            JOIN technician_skills s ON t.id = s.technician_id
            WHERE s.skill = ? AND t.is_available = 1
        """, (job.issue_type,)).fetchall()

        ranked = []

        for technician in candidates:
            distance = calculate_proximity(
                job.zip_code,
                technician["zip_code"]
            )

            if distance is not None:
                ranked.append({
                    "id": technician["id"],
                    "name": technician["name"],
                    "distance": distance
                })

        # Nearest technician first; lower ID breaks ties
        ranked.sort(key=lambda item: (item["distance"], item["id"]))

        selected = None

        for technician in ranked:
            conflict = conn.execute("""
                SELECT a.id
                FROM assignments a
                JOIN jobs j ON j.id = a.job_id
                WHERE a.technician_id = ?
                  AND j.scheduled_start < ?
                  AND j.scheduled_end > ?
                LIMIT 1
            """, (
                technician["id"],
                job.scheduled_end.isoformat(),
                job.scheduled_start.isoformat()
            )).fetchone()

            if conflict is None:
                selected = technician
                break

        # Assign technician or create manager alert
        if selected is not None:
            conn.execute("""
                INSERT INTO assignments (job_id, technician_id)
                VALUES (?, ?)
            """, (job_id, selected["id"]))

            conn.execute("""
                UPDATE jobs SET status = 'ASSIGNED' WHERE id = ?
            """, (job_id,))

            result = {
                "job_id": job_id,
                "status": "ASSIGNED",
                "technician_id": selected["id"],
                "technician_name": selected["name"],
                "proximity_score": selected["distance"],
                "message": "Technician assigned successfully"
            }

        else:
            reason = (
                "No skilled and available technician in the "
                "supported service area or all matching "
                "technicians have overlapping bookings."
            )

            conn.execute("""
                UPDATE jobs SET status = 'UNASSIGNED' WHERE id = ?
            """, (job_id,))

            conn.execute("""
                INSERT INTO manager_alerts (job_id, reason)
                VALUES (?, ?)
            """, (job_id, reason))

            result = {
                "job_id": job_id,
                "status": "UNASSIGNED",
                "message": "Manager intervention required",
                "reason": reason
            }

        # Record every new request, regardless of outcome
        conn.execute("""
            INSERT INTO incoming_requests (
                customer_name, issue_type, zip_code,
                scheduled_start, scheduled_end,
                outcome, job_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            job.customer_name,
            job.issue_type,
            job.zip_code,
            job.scheduled_start.isoformat(),
            job.scheduled_end.isoformat(),
            result["status"],
            job_id
        ))

        conn.commit()
        return result

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()
