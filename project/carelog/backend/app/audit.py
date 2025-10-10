"""
backend/app/audit.py
====================

This module provides functionality for recording **audit logs** in the system.

Audit logs are an essential part of maintaining **accountability, security, and traceability** within any application. 
They record who performed what action and when, helping administrators:
- Track user activities,
- Detect unauthorized or suspicious behavior,
- Reconstruct historical events for debugging or compliance reviews.

Example use case:
-----------------
When a user updates their profile, deletes a record, or performs an administrative action,
an entry can be recorded using this module to ensure every important operation is traceable.

Typical stored information:
- The user who performed the action (user_id)
- The action itself (e.g., "Deleted student record", "Approved transaction")
- Any additional details about what was affected (details)
- The exact time it occurred (timestamp)
"""

from backend.models import AuditLog  # The ORM model representing the audit_log table
import datetime


def audit_log(db, user_id, action, details=None):
    """
    Record a user or system action in the audit log.

    Parameters
    ----------
    db : SQLAlchemy Session
        The active database session used to interact with the database.
        Typically injected from the application context (e.g., via dependency injection in FastAPI or Flask).
    
    user_id : int | str
        The unique identifier of the user performing the action.
        This helps track which user executed the specific operation.
    
    action : str
        A clear and concise description of the action performed.
        Example: "Created new student record", "Approved invoice #1234", "Logged in".
    
    details : dict | None, optional
        Optional dictionary containing extra contextual information about the action.
        For example, you might include:
        - IDs of affected records,
        - Previous and updated values,
        - API endpoint called, etc.
        Defaults to None if no extra details are needed.

    Returns
    -------
    None
        This function does not return anything. It simply commits an audit entry to the database.

    Behavior
    --------
    1. Creates a new `AuditLog` record.
    2. Populates it with the user ID, action description, optional details, and the current UTC timestamp.
    3. Saves (commits) the record to the database permanently.

    Example
    -------
    >>> audit_log(db=session, user_id=42, action="Deleted school record", details={"school_id": 101})
    
    This will create a database entry like:
    {
        "user_id": 42,
        "action": "Deleted school record",
        "details": "{'school_id': 101}",
        "timestamp": "2025-10-10T11:22:33Z"
    }

    Notes
    -----
    - The database must contain an `AuditLog` model/table for this to work.
    - It’s good practice to call `audit_log()` after every critical or sensitive operation.
    - Use UTC timestamps to ensure consistent logging across servers in different time zones.
    """

    # Create a new audit log entry.
    # The `AuditLog` model is expected to have fields like:
    # id (auto-increment), user_id, action, details, timestamp
    audit_entry = AuditLog(
        user_id=user_id,
        action=action,
        details=str(details) if details else None,  # Convert dict to string for safe storage
        timestamp=datetime.datetime.utcnow()  # Record the time in UTC for consistency
    )

    # Add the new entry to the session (a temporary holding area for DB changes)
    db.add(audit_entry)

    # Commit (save) the entry to make it permanent in the database
    db.commit()
