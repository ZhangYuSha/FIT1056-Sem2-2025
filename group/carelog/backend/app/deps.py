"""
backend/app/deps.py
===================

This module defines common **dependencies** used across the FastAPI backend.

In FastAPI, *dependencies* are reusable components that can be “injected” into route handlers.
They simplify logic reuse and ensure consistent behavior — such as:
- Managing database sessions,
- Checking authentication or user roles,
- Applying permission restrictions on certain endpoints.

This module focuses on:
1. **Database session management** — ensuring each request gets its own connection.
2. **Role-based access control (RBAC)** — ensuring only users with proper roles can access protected routes.
3. **User authentication checks** — ensuring a valid user is logged in before proceeding.
"""

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Iterable
from backend.database import get_session as SessionLocal
from backend.auth import get_current_user


# -------------------------------------------------------------------
# 1️⃣ Database Dependency
# -------------------------------------------------------------------

def get_db():
    """
    Provides a database session (SQLAlchemy Session) for use in API routes.

    This function is a **FastAPI dependency** that ensures:
    - A new database session is created for each API request.
    - The session is properly closed after the request completes, 
      even if an error occurs.

    Why this is important:
    ----------------------
    In web applications, multiple users can make requests at the same time.
    To prevent database corruption or leaks, each request needs an isolated 
    connection (session). FastAPI handles this neatly using dependency injection.

    Yields
    ------
    db : Session
        A SQLAlchemy database session object that can be used for queries,
        inserts, updates, and deletes.

    Example
    -------
    >>> @router.get("/users")
    >>> def list_users(db: Session = Depends(get_db)):
    >>>     return db.query(User).all()

    Notes
    -----
    - Always use `Depends(get_db)` in FastAPI routes to ensure safe, 
      automatic session handling.
    - The session is closed in a `finally` block to guarantee cleanup.
    """
    db = SessionLocal()
    try:
        yield db  # Provide the database session to the route handler
    finally:
        db.close()  # Ensure the session is closed no matter what happens


# -------------------------------------------------------------------
# 2️⃣ Role Normalization Helper
# -------------------------------------------------------------------

def _normalize_role(role: str) -> str:
    """
    Clean and standardize a role string for comparison.

    This helper function ensures that role comparisons are **case-insensitive**
    and free of accidental spaces.

    Parameters
    ----------
    role : str
        The role name as stored in the user record or specified in the system.

    Returns
    -------
    str
        A lowercase, trimmed version of the input role.

    Example
    -------
    >>> _normalize_role("  Admin ")
    'admin'

    Purpose
    -------
    Makes it easier to compare roles like "Admin", "admin", or " ADMIN ".
    """
    return (role or "").strip().lower()


# -------------------------------------------------------------------
# 3️⃣ Role-Based Access Control (RBAC)
# -------------------------------------------------------------------

def require_role(*roles: str):
    """
    Restrict access to users who possess one of the specified roles.

    This function returns a FastAPI dependency that checks whether
    the currently authenticated user’s role matches any of the allowed ones.

    Parameters
    ----------
    *roles : str
        One or more valid role names (e.g., "admin", "teacher", "student").
        Case-insensitive.

    Raises
    ------
    HTTPException
        If the user does not have one of the allowed roles (403 Forbidden).
    ValueError
        If no roles are provided (for developer safety).

    Returns
    -------
    function
        A dependency function that FastAPI will execute before the route logic.

    Example
    -------
    >>> @router.post("/admin/create")
    >>> def create_admin_item(current_user = Depends(require_role("admin"))):
    >>>     return {"message": "Admin action successful."}

    How it works
    ------------
    1. The `get_current_user` dependency retrieves the currently logged-in user.
    2. `_normalize_role()` ensures consistent lowercase comparison.
    3. If the user’s role is not allowed, a `403 Forbidden` HTTP error is raised.

    Security Tip
    -------------
    This is a lightweight yet effective way to enforce **Role-Based Access Control (RBAC)**.
    """
    allowed = {_normalize_role(r) for r in roles if r}
    if not allowed:
        raise ValueError("At least one role must be supplied to require_role")

    def role_dependency(current_user=Depends(get_current_user)):
        if _normalize_role(current_user.role) not in allowed:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return current_user

    return role_dependency


def require_any_role(roles: Iterable[str]):
    """
    An alternative, more readable wrapper for `require_role`.

    Allows you to pass a list or tuple of roles instead of separate arguments.

    Parameters
    ----------
    roles : Iterable[str]
        A list or tuple of allowed roles.

    Returns
    -------
    function
        A FastAPI dependency equivalent to `require_role(*roles)`.

    Example
    -------
    >>> allowed_roles = ["admin", "teacher"]
    >>> @router.get("/reports")
    >>> def view_reports(current_user = Depends(require_any_role(allowed_roles))):
    >>>     return {"message": "Access granted"}
    """
    return require_role(*roles)


# -------------------------------------------------------------------
# 4️⃣ Authentication Requirement
# -------------------------------------------------------------------

def require_authenticated(current_user=Depends(get_current_user)):
    """
    Ensure that a valid, authenticated user is present in the request.

    This dependency simply ensures the user is logged in, without checking roles.
    It relies on your authentication system to:
    - Verify tokens or sessions,
    - Retrieve user details (via `get_current_user`).

    Parameters
    ----------
    current_user : object
        Automatically injected by FastAPI via the `get_current_user` dependency.
        Represents the authenticated user.

    Returns
    -------
    object
        The authenticated user object.

    Example
    -------
    >>> @router.get("/profile")
    >>> def get_profile(current_user = Depends(require_authenticated)):
    >>>     return {"username": current_user.username}

    Notes
    -----
    - You must implement `get_current_user` in your authentication system.
    - If the user is not authenticated, FastAPI should raise an HTTP 401 error
      before reaching this dependency.
    """
    return current_user

