# backend/database.py
import os
from pathlib import Path
from sqlmodel import SQLModel, create_engine, Session

DB_FILE = Path(__file__).parent / "carelog.db"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DB_FILE}")


connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, echo=False, connect_args=connect_args)

def create_db_and_tables():
    SQLModel.metadata.create_all(engine)
    _run_migrations()

def get_session():
    session = Session(engine)
    session.expire_on_commit = False
    return session


def _run_migrations():
    """Apply simple, idempotent schema tweaks for existing databases."""
    if not DATABASE_URL.startswith("sqlite"):
        return

    with engine.begin() as conn:
        rows = conn.exec_driver_sql("PRAGMA table_info(auditlog)").fetchall()
        columns = {row[1] for row in rows}
        if "details" not in columns:
            conn.exec_driver_sql("ALTER TABLE auditlog ADD COLUMN details TEXT")
