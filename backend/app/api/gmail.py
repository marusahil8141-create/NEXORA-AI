import os
import json
import logging
import threading

from pathlib import Path
from typing import Optional
from datetime import datetime, timezone

from dotenv import load_dotenv

from fastapi import (
    APIRouter,
    HTTPException,
    Query,
    Request,
    Depends
)

from fastapi.responses import HTMLResponse

from google_auth_oauthlib.flow import Flow
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request as GoogleRequest
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from app.api.auth import get_current_user


# =====================================
# CONFIGURATION
# =====================================

load_dotenv()

logger = logging.getLogger("NEXORA_GMAIL")

router = APIRouter(
    prefix="/gmail",
    tags=["Gmail Integration"]
)

# Local development only.
# Production must use HTTPS.
if os.getenv("ENVIRONMENT", "development") == "development":

    os.environ.setdefault(
        "OAUTHLIB_INSECURE_TRANSPORT",
        "1"
    )


# =====================================
# OAUTH SCOPE FIX
# =====================================

# Google may automatically return additional
# identity scopes such as openid, email and profile.
# Relax token scope validation to allow this behavior.

os.environ.setdefault(
    "OAUTHLIB_RELAX_TOKEN_SCOPE",
    "1"
)

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly"
]


# =====================================
# GOOGLE REDIRECT URI
# =====================================

REDIRECT_URI = os.getenv(
    "GOOGLE_REDIRECT_URI",
    "http://127.0.0.1:8000/gmail/callback"
)


# =====================================
# USER-WISE TOKEN STORAGE
# =====================================

BASE_DIR = Path(__file__).resolve().parents[2]

TOKEN_DIR = BASE_DIR / "data" / "gmail_users"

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

STATE_EXPIRY_SECONDS = 600


# =====================================
# GOOGLE CONFIG
# =====================================

def get_google_config():

    client_id = os.getenv("GOOGLE_CLIENT_ID")

    client_secret = os.getenv("GOOGLE_CLIENT_SECRET")

    if not client_id or not client_secret:

        raise HTTPException(
            status_code=500,
            detail="Google OAuth credentials are missing in .env"
        )

    return {
        "web": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [REDIRECT_URI]
        }
    }


# =====================================
# SAVE CREDENTIALS
# =====================================

def save_credentials(
    credentials: Credentials,
    user_id: int
):

    token_file = get_user_token_file(user_id)

    temporary_file = token_file.with_suffix(".tmp")

    try:

        temporary_file.write_text(
            credentials.to_json(),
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
            "Unable to save Gmail credentials for user %s",
            user_id
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to save Gmail connection."
        )


# =====================================
# GET CREDENTIALS
# =====================================

def get_credentials(user_id: int):

    token_file = get_user_token_file(user_id)

    if not token_file.exists():
        return None

    try:

        credentials = Credentials.from_authorized_user_file(
            str(token_file),
            SCOPES
        )

        if credentials.expired and credentials.refresh_token:

            credentials.refresh(
                GoogleRequest()
            )

            save_credentials(
                credentials,
                user_id
            )

        if not credentials.valid:
            return None

        return credentials

    except Exception:

        logger.exception(
            "Gmail credentials error for user %s",
            user_id
        )

        return None


# =====================================
# GMAIL SERVICE
# =====================================

def get_gmail_service(user_id: int):

    credentials = get_credentials(user_id)

    if not credentials:

        raise HTTPException(
            status_code=401,
            detail="Gmail not connected. Connect Gmail first."
        )

    return build(
        "gmail",
        "v1",
        credentials=credentials,
        cache_discovery=False
    )


# =====================================
# GET HEADER
# =====================================

def get_header(headers, name):

    for header in headers:

        if header.get("name", "").lower() == name.lower():

            return header.get("value", "")

    return ""


# =====================================
# FORMAT EMAIL
# =====================================

def format_message(service, message_id):

    message = service.users().messages().get(
        userId="me",
        id=message_id,
        format="metadata",
        metadataHeaders=[
            "From",
            "To",
            "Subject",
            "Date"
        ]
    ).execute()

    headers = message.get(
        "payload",
        {}
    ).get(
        "headers",
        []
    )

    return {
        "id": message.get("id"),
        "threadId": message.get("threadId"),
        "from": get_header(headers, "From"),
        "to": get_header(headers, "To"),
        "subject": get_header(headers, "Subject"),
        "date": get_header(headers, "Date"),
        "snippet": message.get("snippet", "")
    }


# =====================================
# GMAIL CONNECT
# =====================================

@router.get("/connect")
async def connect_gmail(
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    config = get_google_config()

    try:

        flow = Flow.from_client_config(
            config,
            scopes=SCOPES,
            redirect_uri=REDIRECT_URI,
            autogenerate_code_verifier=True
        )

        flow.redirect_uri = REDIRECT_URI

        authorization_url, state = flow.authorization_url(
            access_type="offline",
            prompt="consent",
            include_granted_scopes="true"
        )

        with state_lock:

            pending_states[state] = {
                "user_id": user_id,
                "code_verifier": flow.code_verifier,
                "created_at": datetime.now(
                    timezone.utc
                ).timestamp()
            }

        logger.info(
            "Gmail OAuth started for user %s",
            user_id
        )

        return {
            "success": True,
            "authorization_url": authorization_url,
            "redirect_uri": REDIRECT_URI,
            "message": "Open authorization_url to connect Gmail."
        }

    except HTTPException:
        raise

    except Exception:

        logger.exception(
            "Gmail connection initialization failed."
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to start Gmail authorization."
        )


# =====================================
# GMAIL CALLBACK
# =====================================

@router.get(
    "/callback",
    response_class=HTMLResponse
)
async def gmail_callback(
    request: Request,
    state: Optional[str] = None,
    error: Optional[str] = None
):

    if error:

        if state:

            with state_lock:
                pending_states.pop(state, None)

        return HTMLResponse(
            """
            <!DOCTYPE html>
            <html>
            <body style="
                background:#09090b;
                color:white;
                font-family:Arial;
                text-align:center;
                padding:80px;
            ">
                <h2>Gmail authorization cancelled.</h2>
                <p>You can close this window.</p>
            </body>
            </html>
            """,
            status_code=400
        )

    if not state:

        raise HTTPException(
            status_code=400,
            detail="Missing OAuth state. Please connect Gmail again."
        )

    # Validate and consume OAuth state.

    with state_lock:

        oauth_data = pending_states.pop(
            state,
            None
        )

    if not oauth_data:

        raise HTTPException(
            status_code=400,
            detail="Invalid or expired OAuth state. Please connect Gmail again."
        )

    # Check state expiry.

    age = (
        datetime.now(timezone.utc).timestamp()
        - oauth_data["created_at"]
    )

    if age > STATE_EXPIRY_SECONDS:

        raise HTTPException(
            status_code=400,
            detail="Gmail authorization expired. Please connect again."
        )

    user_id = oauth_data["user_id"]

    code_verifier = oauth_data.get(
        "code_verifier"
    )

    try:

        flow = Flow.from_client_config(
            get_google_config(),
            scopes=SCOPES,
            state=state,
            redirect_uri=REDIRECT_URI,
            code_verifier=code_verifier
        )

        flow.redirect_uri = REDIRECT_URI

        # Exchange authorization code for tokens.

        flow.fetch_token(
            authorization_response=str(request.url)
        )

        credentials = flow.credentials

        if not credentials or not credentials.token:

            raise HTTPException(
                status_code=400,
                detail="Google did not return a valid access token."
            )

        # Save credentials for this NEXORA user only.

        save_credentials(
            credentials,
            user_id
        )

        logger.info(
            "Gmail connected successfully for user %s",
            user_id
        )

        return HTMLResponse(
            """
            <!DOCTYPE html>
            <html>

                <head>
                    <title>NEXORA AI - Gmail Connected</title>

                    <meta name="viewport"
                          content="width=device-width, initial-scale=1">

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
                            Gmail Connected Successfully!
                        </h1>

                        <p>
                            Your Gmail account is now connected
                            to NEXORA AI.
                        </p>

                        <p style="color:#a1a1aa;">
                            You can close this window and
                            return to NEXORA AI.
                        </p>

                    </div>

                </body>

            </html>
            """
        )

    except HTTPException:
        raise

    except Exception:

        logger.exception(
            "Gmail callback failed for user %s",
            user_id
        )

        raise HTTPException(
            status_code=400,
            detail="Gmail authorization failed. Please try connecting again."
        )


# =====================================
# GMAIL CONNECTION STATUS
# =====================================

@router.get("/status")
async def gmail_status(
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    credentials = get_credentials(user_id)

    return {
        "connected": credentials is not None,
        "provider": "Google Gmail",
        "status": (
            "Connected"
            if credentials
            else "Not Connected"
        )
    }


# =====================================
# GMAIL INBOX
# =====================================

@router.get("/inbox")
async def gmail_inbox(
    max_results: int = Query(
        10,
        ge=1,
        le=50
    ),
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    try:

        service = get_gmail_service(user_id)

        results = service.users().messages().list(
            userId="me",
            maxResults=max_results,
            labelIds=["INBOX"]
        ).execute()

        messages = results.get(
            "messages",
            []
        )

        emails = []

        for message in messages:

            emails.append(
                format_message(
                    service,
                    message["id"]
                )
            )

        return {
            "success": True,
            "total": len(emails),
            "emails": emails
        }

    except HTTPException:
        raise

    except HttpError:

        logger.exception(
            "Gmail inbox error for user %s",
            user_id
        )

        raise HTTPException(
            status_code=502,
            detail="Unable to fetch Gmail inbox."
        )


# =====================================
# GMAIL SEARCH
# =====================================

@router.get("/search")
async def search_gmail(
    q: str = Query(
        ...,
        min_length=1,
        max_length=500
    ),
    max_results: int = Query(
        10,
        ge=1,
        le=50
    ),
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    try:

        service = get_gmail_service(user_id)

        results = service.users().messages().list(
            userId="me",
            q=q,
            maxResults=max_results
        ).execute()

        messages = results.get(
            "messages",
            []
        )

        emails = []

        for message in messages:

            emails.append(
                format_message(
                    service,
                    message["id"]
                )
            )

        return {
            "success": True,
            "query": q,
            "total": len(emails),
            "emails": emails
        }

    except HTTPException:
        raise

    except HttpError:

        logger.exception(
            "Gmail search error for user %s",
            user_id
        )

        raise HTTPException(
            status_code=502,
            detail="Gmail search failed."
        )


# =====================================
# GMAIL DISCONNECT
# =====================================

@router.delete("/disconnect")
async def disconnect_gmail(
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    token_file = get_user_token_file(user_id)

    if token_file.exists():

        token_file.unlink()

    # Remove only this user's pending OAuth states.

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

    logger.info(
        "Gmail disconnected for user %s",
        user_id
    )

    return {
        "success": True,
        "connected": False,
        "message": "Gmail disconnected successfully."
    }