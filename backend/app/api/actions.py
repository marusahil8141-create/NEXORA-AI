import logging
import re

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from app.api.auth import get_current_user

from app.actions.mobile_control import (
    get_mobile_status,
    get_device_info,
    open_android_app
)


# ==========================================
# CONFIGURATION
# ==========================================

logger = logging.getLogger("NEXORA_ACTIONS")

router = APIRouter(
    prefix="/actions",
    tags=["Android Actions"]
)


# ==========================================
# REQUEST MODELS
# ==========================================

class OpenAppRequest(BaseModel):

    package_name: str = Field(
        ...,
        min_length=1,
        max_length=200
    )


class VoiceCommandRequest(BaseModel):

    command: str = Field(
        ...,
        min_length=1,
        max_length=500
    )


# ==========================================
# ALLOWED ANDROID APPS
# ==========================================

APP_COMMANDS = {
    "whatsapp": {
        "package": "com.whatsapp",
        "aliases": [
            "whatsapp",
            "વોટ્સએપ"
        ]
    },

    "whatsapp business": {
        "package": "com.whatsapp.w4b",
        "aliases": [
            "whatsapp business",
            "વોટ્સએપ બિઝનેસ"
        ]
    }
}

# Only allow valid Android package names.
PACKAGE_PATTERN = re.compile(
    r"^[a-zA-Z][a-zA-Z0-9_]*(\.[a-zA-Z][a-zA-Z0-9_]*)+$"
)


# ==========================================
# AUTHENTICATION HELPER
# ==========================================

def get_user_id(current_user: dict) -> int:

    user_id = current_user.get("id")

    if not user_id:

        raise HTTPException(
            status_code=401,
            detail="Invalid user session."
        )

    return user_id


# ==========================================
# MOBILE STATUS
# ==========================================

@router.get("/mobile/status")
def mobile_status(
    current_user: dict = Depends(get_current_user)
):

    user_id = get_user_id(current_user)

    try:

        result = get_mobile_status()

        logger.info(
            "Mobile status accessed by user %s",
            user_id
        )

        return result

    except Exception:

        logger.exception(
            "Mobile status failed for user %s",
            user_id
        )

        raise HTTPException(
            status_code=500,
            detail="Could not retrieve mobile status."
        )


# ==========================================
# MOBILE DEVICE INFORMATION
# ==========================================

@router.get("/mobile/info")
def mobile_info(
    current_user: dict = Depends(get_current_user)
):

    user_id = get_user_id(current_user)

    try:

        result = get_device_info()

        logger.info(
            "Device information accessed by user %s",
            user_id
        )

        return result

    except Exception:

        logger.exception(
            "Device information failed for user %s",
            user_id
        )

        raise HTTPException(
            status_code=500,
            detail="Could not retrieve device information."
        )


# ==========================================
# OPEN ANDROID APP
# ==========================================

@router.post("/open-app")
def open_app(
    request: OpenAppRequest,
    current_user: dict = Depends(get_current_user)
):

    user_id = get_user_id(current_user)

    package_name = request.package_name.strip()

    if not PACKAGE_PATTERN.fullmatch(package_name):

        raise HTTPException(
            status_code=400,
            detail="Invalid Android package name."
        )

    try:

        result = open_android_app(package_name)

        if not result.get("success"):

            raise HTTPException(
                status_code=400,
                detail=result.get(
                    "message",
                    "Could not open the requested app."
                )
            )

        logger.info(
            "App opened by user %s: %s",
            user_id,
            package_name
        )

        return result

    except HTTPException:
        raise

    except Exception:

        logger.exception(
            "Open app failed for user %s",
            user_id
        )

        raise HTTPException(
            status_code=500,
            detail="Could not open the requested app."
        )


# ==========================================
# VOICE COMMAND
# ==========================================

@router.post("/voice-command")
def voice_command(
    request: VoiceCommandRequest,
    current_user: dict = Depends(get_current_user)
):

    user_id = get_user_id(current_user)

    command = request.command.strip().lower()

    if not command:

        raise HTTPException(
            status_code=400,
            detail="Voice command cannot be empty."
        )

    # ======================================
    # IDENTIFY REQUESTED APP
    # ======================================

    selected_app = None

    for app_name, app_data in APP_COMMANDS.items():

        for alias in app_data["aliases"]:

            if alias in command:

                selected_app = {
                    "name": app_name,
                    "package": app_data["package"]
                }

                break

        if selected_app:
            break

    if not selected_app:

        return {
            "success": False,
            "message": "Sorry, I could not identify the app.",
            "command": command
        }

    # ======================================
    # EXECUTE APP COMMAND
    # ======================================

    try:

        result = open_android_app(
            selected_app["package"]
        )

        if not result.get("success"):

            raise HTTPException(
                status_code=400,
                detail=result.get(
                    "message",
                    "Could not open app."
                )
            )

        logger.info(
            "Voice command executed by user %s: %s",
            user_id,
            selected_app["name"]
        )

        return {
            "success": True,
            "command": command,
            "app": selected_app["name"],
            "message": f"Opening {selected_app['name']}",
            "result": result
        }

    except HTTPException:
        raise

    except Exception:

        logger.exception(
            "Voice command failed for user %s",
            user_id
        )

        raise HTTPException(
            status_code=500,
            detail="Voice command execution failed."
        )