"""
backend/auth.py
================

This module handles all **authentication and authorization** logic for the backend.

It provides:
- Password hashing and verification (for secure login)
- Password policy validation (to enforce strong passwords)
- Access token creation and decoding (JWT-based authentication)
- User login handling and account lockout after repeated failures
- Retrieval of the currently authenticated user from a request header

Security goals achieved:
------------------------
✅ Protect stored passwords using bcrypt hashing.  
✅ Prevent weak passwords with a strict policy (uppercase + number + minimum length).  
✅ Use JSON Web Tokens (JWT) for secure, stateless authentication.  
✅ Automatically lock accounts after multiple failed login attempts.  
✅ Verify and decode the user identity for each request safely.
"""

import re
from datetime import datetime, timedelta
from jose import jwt
from passlib.context import CryptContext
from fastapi import HTTPException, Header
from sqlmodel import Session, select
from .models import User
from .database import get_session


# -------------------------------------------------------------------
# 1️⃣ PASSWORD HASHING AND POLICY CONFIGURATION
# -------------------------------------------------------------------

# Passlib context defines which encryption algorithm to use for passwords.
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# These constants define how tokens are created and verified.
SECRET_KEY = "CHANGE_THIS_TO_A_STRONG_SECRET_IN_PROD"  # 🔒 Change this in production!
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 8  # 8 hours default token lifespan

# Enforces strong password rules: ≥8 chars, 1 uppercase, 1 number
PASSWORD_REGEX = re.compile(r"^(?=.{8,})(?=.*[A-Z])(?=.*\d).*$")


# -------------------------------------------------------------------
# 2️⃣ PASSWORD UTILITIES
# -------------------------------------------------------------------

def _truncate_for_bcrypt(secret: str) -> str:
    """
    Truncate a secret string to bcrypt's 72-character limit.

    bcrypt only considers the first 72 characters of a password.
    Longer strings are ignored, so this helper ensures consistent hashing.

    Parameters
    ----------
    secret : str
        The plaintext password or secret to truncate.

    Returns
    -------
    str
        The input string limited to 72 characters.
    """
    return secret[:72]


def verify_password(plain: str, hashed: str) -> bool:
    """
    Verify a plaintext password against a stored bcrypt hash.

    Parameters
    ----------
    plain : str
        The plaintext password entered by the user.
    hashed : str
        The bcrypt-hashed password stored in the database.

    Returns
    -------
    bool
        True if the password matches, False otherwise.

    Notes
    -----
    - The plaintext password is truncated before verification for bcrypt compatibility.
    - If the verification fails repeatedly, the account may later be locked.
    """
    return pwd_context.verify(_truncate_for_bcrypt(plain), hashed)


def get_password_hash(password: str) -> str:
    """
    Hash a plaintext password using bcrypt.

    Parameters
    ----------
    password : str
        The plaintext password to hash.

    Returns
    -------
    str
        The bcrypt hash of the password.

    Notes
    -----
    - The password is truncated to 72 characters before hashing.
    - Use this function when creating or updating user passwords.
    """
    return pwd_context.hash(_truncate_for_bcrypt(password))


def validate_password_policy(password: str):
    """
    Enforce password strength rules for all new or updated passwords.

    Parameters
    ----------
    password : str
        The plaintext password to validate.

    Raises
    ------
    HTTPException (status_code=400)
        If the password fails to meet the policy requirements.

    Policy Requirements
    -------------------
    ✅ Minimum 8 characters  
    ✅ At least 1 uppercase letter  
    ✅ At least 1 number  

    Example
    -------
    >>> validate_password_policy("Hello123")  # Passes
    >>> validate_password_policy("hello")     # Raises HTTPException
    """
    if not PASSWORD_REGEX.match(password):
        raise HTTPException(
            status_code=400,
            detail="Password must be >=8 chars, include one uppercase and one number."
        )


# -------------------------------------------------------------------
# 3️⃣ TOKEN (JWT) CREATION AND MANAGEMENT
# -------------------------------------------------------------------

def create_access_token(data: dict, expires_delta: timedelta = None):
    """
    Generate a JSON Web Token (JWT) for authentication.

    Parameters
    ----------
    data : dict
        Dictionary containing user identity details (e.g., {"sub": username, "role": "admin"}).
    expires_delta : timedelta, optional
        Optional custom token lifetime. Defaults to 8 hours.

    Returns
    -------
    str
        Encoded JWT access token string.

    Behavior
    --------
    1. Adds an expiration timestamp ("exp") to the payload.
    2. Signs and encodes the token using `SECRET_KEY` and the defined `ALGORITHM`.
    3. Returns a token that can be attached to HTTP headers for secure requests.

    Example
    -------
    >>> token = create_access_token({"sub": "john_doe", "role": "teacher"})
    """
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


# -------------------------------------------------------------------
# 4️⃣ USER AUTHENTICATION & ACCOUNT LOCKOUT
# -------------------------------------------------------------------

def authenticate_user(session: Session, username: str, password: str):
    """
    Authenticate a user by verifying their username and password.

    Parameters
    ----------
    session : Session
        Active database session used to query users.
    username : str
        The username entered by the user.
    password : str
        The plaintext password entered by the user.

    Returns
    -------
    User | None
        The user object if authentication is successful, else None.

    Behavior
    --------
    - Fetches the user from the database.
    - If the user doesn’t exist → returns None.
    - If the account is locked → raises HTTP 403 (forbidden).
    - If the password is incorrect:
        - Increments the user's failed login count.
        - Locks the account after 5 failed attempts.
        - Commits these updates to the database.
    - If successful:
        - Resets failed login count to 0.
        - Commits success status.
        - Returns the user object.

    Example
    -------
    >>> user = authenticate_user(session, "alice", "Secure123")
    >>> if not user:
    >>>     raise HTTPException(status_code=401, detail="Invalid credentials.")
    """
    statement = select(User).where(User.username == username)
    user = session.exec(statement).first()
    if not user:
        return None

    # Account already locked
    if user.locked:
        raise HTTPException(status_code=403, detail="Account locked due to failed login attempts.")

    # Invalid password
    if not verify_password(password, user.hashed_password):
        user.failed_logins += 1
        # Lock account after 5 failed login attempts
        if user.failed_logins >= 5:
            user.locked = True
        session.add(user)
        session.commit()
        return None

    # Successful login → reset counter
    user.failed_logins = 0
    session.add(user)
    session.commit()
    return user


# -------------------------------------------------------------------
# 5️⃣ RETRIEVE CURRENTLY LOGGED-IN USER FROM REQUEST
# -------------------------------------------------------------------

def get_current_user(authorization: str = Header(...)):
    """
    Extract and verify the current user from the HTTP Authorization header.

    This function is used as a FastAPI dependency (`Depends(get_current_user)`).
    It validates the JWT access token sent by the client and retrieves
    the corresponding user from the database.

    Parameters
    ----------
    authorization : str
        The "Authorization" header value from the incoming HTTP request.
        Expected format: `"Bearer <token>"`.

    Returns
    -------
    User
        The authenticated user object from the database.

    Raises
    ------
    HTTPException (401)
        If the token is invalid, expired, or the user no longer exists.

    Example
    -------
    >>> @router.get("/me")
    >>> def read_user_profile(current_user = Depends(get_current_user)):
    >>>     return {"username": current_user.username, "role": current_user.role}

    Token Flow
    -----------
    1. Client logs in → receives a JWT token.
    2. Client includes it in all requests: `Authorization: Bearer <token>`
    3. Backend decodes and validates it using the secret key.
    4. If valid, retrieves the user and grants access.
    5. If invalid, raises a `401 Unauthorized` error.
    """
    try:
        scheme, token = authorization.split()
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        role = payload.get("role")
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid token")

    # Verify that the user still exists in the system
    with get_session() as session:
        user = session.exec(select(User).where(User.username == username)).first()
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        return user
