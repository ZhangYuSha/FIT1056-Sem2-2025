"""
backend/database.py

This module manages **database setup, connection, and schema creation** for the backend system.

It defines how the application connects to the database, creates tables, and provides functions
for obtaining a working session (connection) to perform operations like queries, inserts, or updates.

By default, the system uses a local SQLite database (`carelog.db`), but it can easily switch
to another database (e.g., PostgreSQL or MySQL) through the `DATABASE_URL` environment variable.

Functions included:
- `create_db_and_tables()`: Creates all tables in the database if they don't already exist.
- `get_session()`: Opens a session to interact safely with the database.
- `_run_migrations()`: Ensures older database files remain compatible by adding missing columns.

This setup is designed for **safety**, **simplicity**, and **cross-environment flexibility**.
"""

import os
from pathlib import Path
from sqlmodel import SQLModel, create_engine, Session


# ------------------------------------------------------------
# DATABASE CONFIGURATION
# ------------------------------------------------------------

# Define the path to the SQLite database file.
# Example: /backend/carelog.db
DB_FILE = Path(__file__).parent / "carelog.db"

# Load database URL from environment variable (e.g., PostgreSQL or MySQL),
# but default to a local SQLite database for development.
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DB_FILE}")

# SQLite requires a special argument to allow multi-thread access.
# For other databases (PostgreSQL/MySQL), this is not needed.
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

# Create the database engine — the core connection point to the database.
# `echo=False` disables verbose SQL logging for cleaner output.
engine = create_engine(DATABASE_URL, echo=False, connect_args=connect_args)


# ------------------------------------------------------------
# DATABASE INITIALIZATION FUNCTIONS
# ------------------------------------------------------------

def create_db_and_tables():
    """
    Create all database tables defined in the SQLModel schema.

    This function:
    1. Creates the database file if it does not exist.
    2. Builds all tables defined by SQLModel classes (e.g., User, Patient, etc.).
    3. Applies simple, safe "migrations" (like adding missing columns) to keep
       the schema up-to-date.

    It’s typically called once during application startup.

    Example:
        from backend.database import create_db_and_tables
        create_db_and_tables()
    """
    SQLModel.metadata.create_all(engine)
    _run_migrations()


def get_session() -> Session:
    """
    Return a new session (connection) to the database.

    A "session" represents an open link to the database that allows
    reading and writing data. Sessions should be used inside a `with`
    block or properly closed to avoid resource leaks.

    Example:
        from backend.database import get_session

        with get_session() as session:
            users = session.exec(select(User)).all()

    Returns:
        Session: An active SQLModel session connected to the database.
    """
    session = Session(engine)
    session.expire_on_commit = False  # Keeps object data available after commit
    return session


# ------------------------------------------------------------
# INTERNAL MIGRATION HELPER
# ------------------------------------------------------------

def _run_migrations():
    """
    Apply small, safe ("idempotent") updates to existing databases.

    This is mainly designed for SQLite-based environments where migrations
    (schema updates) need to be handled without an external tool like Alembic.

    What it does:
    - Checks if the `auditlog` table exists.
    - Ensures it includes a `details` column for storing extra event information.
    - Adds the column if it's missing.

    This function **does nothing** if:
    - The database is not SQLite.
    - The column already exists.

    Example:
        Automatically called by `create_db_and_tables()`.

    Safety:
        This function never deletes or modifies existing data.
        It only adds missing columns if needed.
    """
    # Only run these lightweight migrations on SQLite (local dev setup)
    if not DATABASE_URL.startswith("sqlite"):
        return

    with engine.begin() as conn:
        # Fetch existing table columns for 'auditlog'
        rows = conn.exec_driver_sql("PRAGMA table_info(auditlog)").fetchall()
        columns = {row[1] for row in rows}

        # Add the 'details' column if missing
        if "details" not in columns:
            conn.exec_driver_sql("ALTER TABLE auditlog ADD COLUMN details TEXT")
            # debug print to confirm migration ran
            print("Migration: Added 'details' column to 'auditlog' table.")