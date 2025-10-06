# backend/app/audit.py

def audit_log(db, user_id, action, details=None):
    """
    Log an audit event to the database.
    db: SQLAlchemy session
    user_id: ID of the user performing the action
    action: String describing the action
    details: Optional dict with extra info
    """
    # You need an Audit model/table in your database for this to work.
    from backend.models import AuditLog
    import datetime

    audit_entry = AuditLog(
        user_id=user_id,
        action=action,
        details=str(details) if details else None,
        timestamp=datetime.datetime.utcnow()
    )
    db.add(audit_entry)
    db.commit()