import os
import sqlite3
from datetime import datetime, timedelta, timezone

import jwt

from pwdlib import PasswordHash
from google.auth.transport import requests
from google.oauth2 import id_token

from fastapi import APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr, Field
from dotenv import load_dotenv

from app.database.db import get_db_connection


# =====================================
# ENVIRONMENT
# =====================================

load_dotenv()

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


# =====================================
# CONFIGURATION
# =====================================

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")

if not JWT_SECRET_KEY:
    raise RuntimeError(
        "JWT_SECRET_KEY missing in .env file"
    )

if len(JWT_SECRET_KEY) < 32:
    raise RuntimeError(
        "JWT_SECRET_KEY must contain at least 32 characters"
    )

JWT_ALGORITHM = "HS256"

ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")

password_hash = PasswordHash.recommended()

security = HTTPBearer(
    auto_error=True
)


# =====================================
# REQUEST MODELS
# =====================================

class SignupRequest(BaseModel):

    name: str = Field(
        min_length=2,
        max_length=100
    )

    email: EmailStr

    password: str = Field(
        min_length=8,
        max_length=128
    )


class LoginRequest(BaseModel):

    email: EmailStr

    password: str = Field(
        min_length=1,
        max_length=128
    )


class GoogleLoginRequest(BaseModel):

    credential: str = Field(
        min_length=1
    )


# =====================================
# RESPONSE HELPERS
# =====================================

def create_access_token(user_id: int, email: str, token_version: int = 0):

    now = datetime.now(timezone.utc)

    expire = now + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": str(user_id),
        "email": email,
        "iat": now,
        "exp": expire,
        "ver": token_version
    }

    return jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM
    )


def user_response(user):

    token = create_access_token(
        user["id"],
        user["email"],
        user["token_version"]
    )

    return {
        "success": True,
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"]
        }
    }


# =====================================
# GET CURRENT USER
# =====================================

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):

    token = credentials.credentials

    try:

        payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
            options={
                "require": [
                    "sub",
                    "email",
                    "iat",
                    "exp",
                    "ver"
                ]
            }
        )

        user_id = int(payload["sub"])

        token_version = int(payload["ver"])

        token_email = payload["email"]

        if not isinstance(token_email, str):
            raise ValueError("Invalid token email")

    except (
        jwt.InvalidTokenError,
        TypeError,
        ValueError,
        KeyError
    ):

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={
                "WWW-Authenticate": "Bearer"
            }
        )

    conn = get_db_connection()

    try:

        user = conn.execute(
            """
            SELECT
                id,
                name,
                email,
                is_active,
                token_version
            FROM users
            WHERE id = ?
            """,
            (user_id,)
        ).fetchone()

    finally:

        conn.close()

    if not user:

        raise HTTPException(
            status_code=401,
            detail="User not found"
        )

    if not user["is_active"]:

        raise HTTPException(
            status_code=401,
            detail="Account is inactive"
        )

    # =====================================
    # TOKEN VERSION VALIDATION
    # =====================================

    if user["token_version"] != token_version:

        raise HTTPException(
            status_code=401,
            detail="Session expired. Please login again."
        )

    # =====================================
    # EMAIL VALIDATION
    # =====================================

    if user["email"].lower() != token_email.lower():

        raise HTTPException(
            status_code=401,
            detail="Invalid authentication token"
        )

    return dict(user)


# =====================================
# SIGNUP
# =====================================

@router.post("/signup")
def signup(data: SignupRequest):

    name = data.name.strip()

    email = data.email.strip().lower()

    if len(name) < 2:

        raise HTTPException(
            status_code=400,
            detail="Name must contain at least 2 characters"
        )

    if not data.password.strip():

        raise HTTPException(
            status_code=400,
            detail="Password cannot be empty"
        )

    hashed_password = password_hash.hash(
        data.password
    )

    conn = get_db_connection()

    try:

        conn.execute("BEGIN IMMEDIATE")

        existing_user = conn.execute(
            """
            SELECT id
            FROM users
            WHERE email = ?
            """,
            (email,)
        ).fetchone()

        if existing_user:

            raise HTTPException(
                status_code=409,
                detail="Email already registered"
            )

        cursor = conn.execute(
            """
            INSERT INTO users (
                name,
                email,
                password_hash,
                token_version
            )
            VALUES (?, ?, ?, 0)
            """,
            (
                name,
                email,
                hashed_password
            )
        )

        user_id = cursor.lastrowid

        user = conn.execute(
            """
            SELECT
                id,
                name,
                email,
                is_active,
                token_version
            FROM users
            WHERE id = ?
            """,
            (user_id,)
        ).fetchone()

        conn.commit()

        return user_response(user)

    except HTTPException:

        conn.rollback()
        raise

    except sqlite3.IntegrityError:

        conn.rollback()

        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    except Exception:

        conn.rollback()

        raise HTTPException(
            status_code=500,
            detail="Signup failed"
        )

    finally:

        conn.close()


# =====================================
# LOGIN
# =====================================

@router.post("/login")
def login(data: LoginRequest):

    email = data.email.strip().lower()

    conn = get_db_connection()

    try:

        user = conn.execute(
            """
            SELECT
                id,
                name,
                email,
                password_hash,
                is_active,
                token_version
            FROM users
            WHERE email = ?
            """,
            (email,)
        ).fetchone()

    finally:

        conn.close()

    if not user or not user["password_hash"]:

        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    try:

        password_valid = password_hash.verify(
            data.password,
            user["password_hash"]
        )

    except Exception:

        password_valid = False

    if not password_valid:

        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    if not user["is_active"]:

        raise HTTPException(
            status_code=403,
            detail="Account is inactive"
        )

    return user_response(user)


# =====================================
# GOOGLE SIGN-IN
# =====================================

@router.post("/google")
def google_login(data: GoogleLoginRequest):

    if not GOOGLE_CLIENT_ID:

        raise HTTPException(
            status_code=500,
            detail="Google OAuth is not configured"
        )

    # =====================================
    # VERIFY GOOGLE TOKEN
    # =====================================

    try:

        google_user = id_token.verify_oauth2_token(
            data.credential,
            requests.Request(),
            GOOGLE_CLIENT_ID
        )

        google_id = google_user["sub"]

        email = google_user["email"].strip().lower()

        name = google_user.get(
            "name",
            "NEXORA User"
        ).strip()

        if not google_user.get("email_verified"):

            raise HTTPException(
                status_code=401,
                detail="Google email is not verified"
            )

        if not email or not google_id:

            raise HTTPException(
                status_code=401,
                detail="Invalid Google account"
            )

        if not name:
            name = "NEXORA User"

    except HTTPException:
        raise

    except Exception:

        raise HTTPException(
            status_code=401,
            detail="Google authentication failed"
        )

    # =====================================
    # DATABASE OPERATIONS
    # =====================================

    conn = get_db_connection()

    try:

        conn.execute("BEGIN IMMEDIATE")

        user = conn.execute(
            """
            SELECT
                id,
                name,
                email,
                google_id,
                password_hash,
                is_active,
                token_version
            FROM users
            WHERE google_id = ? OR email = ?
            """,
            (
                google_id,
                email
            )
        ).fetchone()

        if user:

            if (
                user["google_id"]
                and user["google_id"] != google_id
            ):

                raise HTTPException(
                    status_code=409,
                    detail="Google account does not match"
                )

            if not user["is_active"]:

                raise HTTPException(
                    status_code=403,
                    detail="Account is inactive"
                )

            conn.execute(
                """
                UPDATE users
                SET
                    google_id = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    google_id,
                    user["id"]
                )
            )

            user = conn.execute(
                """
                SELECT
                    id,
                    name,
                    email,
                    is_active,
                    token_version
                FROM users
                WHERE id = ?
                """,
                (user["id"],)
            ).fetchone()

        else:

            cursor = conn.execute(
                """
                INSERT INTO users (
                    name,
                    email,
                    google_id,
                    token_version
                )
                VALUES (?, ?, ?, 0)
                """,
                (
                    name,
                    email,
                    google_id
                )
            )

            user_id = cursor.lastrowid

            user = conn.execute(
                """
                SELECT
                    id,
                    name,
                    email,
                    is_active,
                    token_version
                FROM users
                WHERE id = ?
                """,
                (user_id,)
            ).fetchone()

        conn.commit()

        return user_response(user)

    except HTTPException:

        conn.rollback()
        raise

    except sqlite3.IntegrityError:

        conn.rollback()

        raise HTTPException(
            status_code=409,
            detail="Google account is already registered"
        )

    except Exception:

        conn.rollback()

        raise HTTPException(
            status_code=500,
            detail="Google login failed"
        )

    finally:

        conn.close()


# =====================================
# CURRENT USER PROFILE
# =====================================

@router.get("/me")
def get_profile(
    user=Depends(get_current_user)
):

    return {
        "success": True,
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"]
        }
    }


# =====================================
# SECURE LOGOUT
# =====================================

@router.post("/logout")
def logout(
    user=Depends(get_current_user)
):

    conn = get_db_connection()

    try:

        # Increment token version.
        # All previously issued tokens for this user
        # will become invalid.

        cursor = conn.execute(
            """
            UPDATE users
            SET
                token_version = token_version + 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            AND token_version = ?
            AND is_active = 1
            """,
            (
                user["id"],
                user["token_version"]
            )
        )

        conn.commit()

        if cursor.rowcount != 1:

            raise HTTPException(
                status_code=401,
                detail="Session already expired"
            )

        return {
            "success": True,
            "message": "Logged out successfully"
        }

    finally:

        conn.close()