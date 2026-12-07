import sqlite3
import os
from pathlib import Path

# Store the database in the main project folder
BASE_DIR = Path(__file__).resolve().parent.parent

# Use a separate database when running automated tests
DB_PATH = Path(
    os.getenv("DISPATCH_DB_PATH", str(BASE_DIR / "dispatch.db"))
)


def get_connection():
    """Create and return a connection to SQLite."""
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db():
    """Create all tables required by the dispatch system."""

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS technicians (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                zip_code TEXT NOT NULL,
                is_available INTEGER NOT NULL DEFAULT 1
                    CHECK (is_available IN (0, 1))
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS technician_skills (
                technician_id INTEGER NOT NULL,
                skill TEXT NOT NULL,
                PRIMARY KEY (technician_id, skill),
                FOREIGN KEY (technician_id)
                    REFERENCES technicians(id)
                    ON DELETE CASCADE
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT NOT NULL,
                issue_type TEXT NOT NULL,
                zip_code TEXT NOT NULL,
                scheduled_start TEXT NOT NULL,
                scheduled_end TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'PENDING',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS assignments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id INTEGER NOT NULL UNIQUE,
                technician_id INTEGER NOT NULL,
                assigned_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (job_id) REFERENCES jobs(id),
                FOREIGN KEY (technician_id) REFERENCES technicians(id)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS manager_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id INTEGER NOT NULL,
                reason TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'OPEN',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (job_id) REFERENCES jobs(id)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS incoming_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT NOT NULL,
                issue_type TEXT NOT NULL,
                zip_code TEXT NOT NULL,
                scheduled_start TEXT NOT NULL,
                scheduled_end TEXT NOT NULL,
                outcome TEXT NOT NULL,
                job_id INTEGER NOT NULL,
                duplicate_of_job_id INTEGER,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (job_id) REFERENCES jobs(id)
            )
        """)

        # Useful indexes for later job and technician lookups
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_technicians_zip
            ON technicians(zip_code)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_jobs_status
            ON jobs(status)
        """)

    print("Database tables created successfully.")


def seed_technicians():
    """Insert 10 mock technicians and their skills."""

    technicians = [
        (1, "Ravi Kumar", "500032", 1),
        (2, "Arjun Reddy", "500034", 1),
        (3, "Suresh Rao", "500081", 1),
        (4, "Kiran Kumar", "500084", 0),
        (5, "Manoj Sharma", "500090", 1),
        (6, "Vikram Singh", "500072", 1),
        (7, "Rahul Verma", "500016", 1),
        (8, "Ajay Reddy", "500003", 0),
        (9, "Naveen Kumar", "500018", 1),
        (10, "Prakash Rao", "500029", 1)
    ]

    skills = [
        (1, "AC"),
        (1, "REFRIGERATOR"),
        (2, "WASHING_MACHINE"),
        (2, "MICROWAVE"),
        (3, "AC"),
        (3, "WASHING_MACHINE"),
        (4, "REFRIGERATOR"),
        (5, "MICROWAVE"),
        (5, "AC"),
        (6, "REFRIGERATOR"),
        (6, "WASHING_MACHINE"),
        (7, "AC"),
        (7, "MICROWAVE"),
        (8, "WASHING_MACHINE"),
        (9, "REFRIGERATOR"),
        (9, "AC"),
        (10, "MICROWAVE"),
        (10, "WASHING_MACHINE")
    ]

    with get_connection() as conn:

        conn.executemany("""
            INSERT OR IGNORE INTO technicians
            (id, name, zip_code, is_available)
            VALUES (?, ?, ?, ?)
        """, technicians)

        conn.executemany("""
            INSERT OR IGNORE INTO technician_skills
            (technician_id, skill)
            VALUES (?, ?)
        """, skills)

    print("10 mock technicians and their skills inserted.")


def show_technicians():
    """Display technicians along with their skills."""

    with get_connection() as conn:
        rows = conn.execute("""
            SELECT
                t.id,
                t.name,
                t.zip_code,
                t.is_available,
                GROUP_CONCAT(s.skill, ', ') AS skills
            FROM technicians t
            LEFT JOIN technician_skills s
                ON t.id = s.technician_id
            GROUP BY t.id
            ORDER BY t.id
        """).fetchall()

    print("\nTECHNICIAN DATABASE")
    print("-" * 85)

    for row in rows:
        availability = (
            "Available" if row["is_available"] else "Unavailable"
        )

        print(
            f'{row["id"]:2} | '
            f'{row["name"]:15} | '
            f'{row["zip_code"]} | '
            f'{availability:11} | '
            f'{row["skills"]}'
        )


if __name__ == "__main__":
    init_db()
    seed_technicians()
    show_technicians()
