import os
import json
import secrets
import urllib.parse
import urllib.request
import urllib.error
import logging
import threading

from pathlib import Path
from datetime import datetime, timezone

from dotenv import load_dotenv

from fastapi import (
    APIRouter,
    HTTPException,
    Query,
    Depends,
    Request
)

from fastapi.responses import HTMLResponse

from app.api.auth import get_current_user


# =====================================
# CONFIGURATION
# =====================================

load_dotenv()

logger = logging.getLogger("NEXORA_GITHUB")

router = APIRouter(
    prefix="/github",
    tags=["GitHub Integration"]
)

CLIENT_ID = os.getenv("GITHUB_CLIENT_ID")

CLIENT_SECRET = os.getenv("GITHUB_CLIENT_SECRET")

REDIRECT_URI = os.getenv(
    "GITHUB_REDIRECT_URI",
    "http://127.0.0.1:8000/github/callback"
)


# =====================================
# USER TOKEN STORAGE
# =====================================

BASE_DIR = Path(__file__).resolve().parents[2]

TOKEN_DIR = BASE_DIR / "data" / "github_users"

TOKEN_DIR.mkdir(
    parents=True,
    exist_ok=True
)


def get_user_token_file(user_id: int) -> Path:

    if not isinstance(user_id, int) or user_id <= 0:

        raise HTTPException(
            status_code=401,
            detail="Invalid user account."
        )

    return TOKEN_DIR / f"user_{user_id}.json"


# =====================================
# OAUTH STATE STORAGE
# =====================================

pending_states = {}

state_lock = threading.Lock()


# =====================================
# CHECK CONFIGURATION
# =====================================

def check_config():

    if not CLIENT_ID or not CLIENT_SECRET:

        raise HTTPException(
            status_code=500,
            detail="GitHub OAuth credentials missing in .env"
        )


# =====================================
# HTTP REQUEST
# =====================================

def github_request(
    url,
    method="GET",
    data=None,
    token=None
):

    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "NEXORA-AI"
    }

    if token:

        headers["Authorization"] = f"Bearer {token}"

    body = None

    if data is not None:

        body = urllib.parse.urlencode(
            data
        ).encode()

        headers["Content-Type"] = (
            "application/x-www-form-urlencoded"
        )

    request = urllib.request.Request(
        url,
        data=body,
        headers=headers,
        method=method
    )

    try:

        with urllib.request.urlopen(
            request,
            timeout=30
        ) as response:

            return json.loads(
                response.read().decode()
            )

    except urllib.error.HTTPError as error:

        detail = error.read().decode(
            errors="replace"
        )

        logger.error(
            "GitHub API error: %s",
            detail
        )

        raise HTTPException(
            status_code=error.code,
            detail="GitHub API request failed."
        )

    except HTTPException:

        raise

    except Exception:

        logger.exception(
            "GitHub connection error."
        )

        raise HTTPException(
            status_code=502,
            detail="Unable to connect to GitHub."
        )


# =====================================
# TOKEN STORAGE
# =====================================

def save_token(
    token_data: dict,
    user_id: int
):

    token_file = get_user_token_file(
        user_id
    )

    temporary_file = token_file.with_suffix(
        ".tmp"
    )

    try:

        temporary_file.write_text(
            json.dumps(
                token_data,
                indent=4
            ),
            encoding="utf-8"
        )

        os.replace(
            temporary_file,
            token_file
        )

    except Exception:

        if temporary_file.exists():
            temporary_file.unlink()

        logger.exception(
            "Could not save GitHub token for user %s.",
            user_id
        )

        raise HTTPException(
            status_code=500,
            detail="Could not save GitHub connection."
        )


def get_token(user_id: int):

    token_file = get_user_token_file(
        user_id
    )

    if not token_file.exists():
        return None

    try:

        return json.loads(
            token_file.read_text(
                encoding="utf-8"
            )
        )

    except Exception:

        logger.exception(
            "GitHub token read failed for user %s.",
            user_id
        )

        return None


# =====================================
# REFRESH ACCESS TOKEN
# =====================================

def refresh_token_if_needed(
    token_data,
    user_id: int
):

    expires_at = token_data.get(
        "expires_at"
    )

    if not expires_at:
        return token_data

    try:

        expiry = datetime.fromisoformat(
            expires_at
        )

        if expiry.tzinfo is None:

            expiry = expiry.replace(
                tzinfo=timezone.utc
            )

        if expiry > datetime.now(timezone.utc):
            return token_data

    except Exception:

        logger.warning(
            "Invalid GitHub token expiry for user %s.",
            user_id
        )

        raise HTTPException(
            status_code=401,
            detail="GitHub token expiry is invalid. Please reconnect GitHub."
        )

    refresh = token_data.get(
        "refresh_token"
    )

    if not refresh:

        raise HTTPException(
            status_code=401,
            detail="GitHub token expired. Please reconnect GitHub."
        )

    refreshed = github_request(
        "https://github.com/login/oauth/access_token",
        method="POST",
        data={
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "grant_type": "refresh_token",
            "refresh_token": refresh
        }
    )

    if "access_token" not in refreshed:

        raise HTTPException(
            status_code=401,
            detail="GitHub token refresh failed. Reconnect GitHub."
        )

    refreshed["expires_at"] = datetime.fromtimestamp(
        datetime.now(timezone.utc).timestamp()
        + refreshed.get("expires_in", 0),
        timezone.utc
    ).isoformat()

    # Preserve refresh token if provider does not return a new one.
    if not refreshed.get("refresh_token"):

        refreshed["refresh_token"] = refresh

    save_token(
        refreshed,
        user_id
    )

    return refreshed


# =====================================
# GET ACCESS TOKEN
# =====================================

def get_access_token(user_id: int):

    token_data = get_token(
        user_id
    )

    if not token_data:

        raise HTTPException(
            status_code=401,
            detail="GitHub not connected."
        )

    token_data = refresh_token_if_needed(
        token_data,
        user_id
    )

    access_token = token_data.get(
        "access_token"
    )

    if not access_token:

        raise HTTPException(
            status_code=401,
            detail="GitHub access token is unavailable."
        )

    return access_token


# =====================================
# GITHUB CONNECT
# =====================================

@router.get("/connect")
async def connect_github(
    current_user: dict = Depends(get_current_user)
):

    check_config()

    user_id = current_user["id"]

    state = secrets.token_urlsafe(48)

    with state_lock:

        pending_states[state] = {
            "user_id": user_id,
            "created_at": datetime.now(
                timezone.utc
            ).timestamp()
        }

    params = {
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "scope": "repo read:user",
        "state": state
    }

    authorization_url = (
        "https://github.com/login/oauth/authorize?"
        + urllib.parse.urlencode(params)
    )

    return {
        "success": True,
        "authorization_url": authorization_url,
        "message": "Open authorization_url to connect GitHub."
    }


# =====================================
# GITHUB CALLBACK
# =====================================

@router.get(
    "/callback",
    response_class=HTMLResponse
)
async def github_callback(
    request: Request,
    code: str = None,
    state: str = None,
    error: str = None
):

    if error:

        return HTMLResponse(
            """
            <h2>GitHub authorization cancelled.</h2>
            <p>You can close this window.</p>
            """,
            status_code=400
        )

    if not code or not state:

        raise HTTPException(
            status_code=400,
            detail="Invalid GitHub authorization request."
        )

    # VALIDATE AND CONSUME STATE

    with state_lock:

        state_data = pending_states.pop(
            state,
            None
        )

    if not state_data:

        raise HTTPException(
            status_code=400,
            detail="Invalid or expired OAuth state. Please connect again."
        )

    # EXPIRE OLD STATE

    age = (
        datetime.now(timezone.utc).timestamp()
        - state_data["created_at"]
    )

    if age > 600:

        raise HTTPException(
            status_code=400,
            detail="GitHub authorization expired. Please connect again."
        )

    user_id = state_data["user_id"]

    check_config()

    # EXCHANGE CODE FOR TOKEN

    token_data = github_request(
        "https://github.com/login/oauth/access_token",
        method="POST",
        data={
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "code": code,
            "redirect_uri": REDIRECT_URI
        }
    )

    if "access_token" not in token_data:

        raise HTTPException(
            status_code=400,
            detail="GitHub authorization failed."
        )

    if token_data.get("expires_in"):

        token_data["expires_at"] = datetime.fromtimestamp(
            datetime.now(timezone.utc).timestamp()
            + token_data["expires_in"],
            timezone.utc
        ).isoformat()

    # GET AUTHENTICATED GITHUB USER

    github_user = github_request(
        "https://api.github.com/user",
        token=token_data["access_token"]
    )

    token_data["github_user_id"] = github_user.get(
        "id"
    )

    token_data["github_username"] = github_user.get(
        "login"
    )

    token_data["connected_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    # SAVE TOKEN FOR THIS NEXORA USER ONLY

    save_token(
        token_data,
        user_id
    )

    logger.info(
        "GitHub connected for NEXORA user %s.",
        user_id
    )

    return HTMLResponse(
        """
        <!DOCTYPE html>
        <html>
        <head>
            <title>NEXORA AI - GitHub Connected</title>
            <meta name="viewport" content="width=device-width, initial-scale=1">
        </head>

        <body style="
            background:#09090b;
            color:white;
            font-family:Arial,sans-serif;
            text-align:center;
            padding:80px 20px;
        ">

            <div style="
                max-width:480px;
                margin:auto;
                background:#18181b;
                border:1px solid #27272a;
                padding:40px;
                border-radius:20px;
            ">

                <div style="
                    font-size:48px;
                    color:#22c55e;
                ">✓</div>

                <h1 style="color:#22c55e;">
                    GitHub Connected!
                </h1>

                <p>
                    Your GitHub account is successfully
                    connected to NEXORA AI.
                </p>

                <p style="color:#a1a1aa;">
                    You can close this window and return
                    to NEXORA AI.
                </p>

            </div>

        </body>
        </html>
        """
    )


# =====================================
# CONNECTION STATUS
# =====================================

@router.get("/status")
async def github_status(
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    token_data = get_token(
        user_id
    )

    if not token_data:

        return {
            "connected": False,
            "provider": "GitHub",
            "status": "Not Connected"
        }

    try:

        token = get_access_token(
            user_id
        )

        user = github_request(
            "https://api.github.com/user",
            token=token
        )

        return {
            "connected": True,
            "provider": "GitHub",
            "username": user.get("login"),
            "name": user.get("name"),
            "status": "Connected"
        }

    except HTTPException as error:

        if error.status_code == 401:

            return {
                "connected": False,
                "provider": "GitHub",
                "status": "Reconnect Required"
            }

        raise


# =====================================
# GET REPOSITORIES
# =====================================

@router.get("/repositories")
async def github_repositories(
    per_page: int = Query(
        30,
        ge=1,
        le=100
    ),
    page: int = Query(
        1,
        ge=1
    ),
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    token = get_access_token(
        user_id
    )

    repositories = github_request(
        "https://api.github.com/user/repos?"
        + urllib.parse.urlencode({
            "visibility": "all",
            "affiliation": "owner,collaborator,organization_member",
            "sort": "updated",
            "per_page": per_page,
            "page": page
        }),
        token=token
    )

    return {
        "success": True,
        "total": len(repositories),
        "repositories": repositories
    }


# =====================================
# REPOSITORY DETAILS
# =====================================

@router.get(
    "/repositories/{owner}/{repo}"
)
async def github_repository_details(
    owner: str,
    repo: str,
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    token = get_access_token(
        user_id
    )

    repository = github_request(
        f"https://api.github.com/repos/"
        f"{urllib.parse.quote(owner, safe='')}/"
        f"{urllib.parse.quote(repo, safe='')}",
        token=token
    )

    return {
        "success": True,
        "repository": repository
    }


# =====================================
# DISCONNECT GITHUB
# =====================================

@router.delete("/disconnect")
async def disconnect_github(
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    token_file = get_user_token_file(
        user_id
    )

    if token_file.exists():

        token_file.unlink()

    # Remove only this user's pending states.

    with state_lock:

        states_to_remove = [
            state
            for state, data in pending_states.items()
            if data["user_id"] == user_id
        ]

        for state in states_to_remove:

            pending_states.pop(
                state,
                None
            )

    return {
        "success": True,
        "connected": False,
        "message": "GitHub disconnected successfully."
    }