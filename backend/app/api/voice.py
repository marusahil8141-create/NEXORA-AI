import os
import logging
import base64

from io import BytesIO
from typing import Optional

from dotenv import load_dotenv

from fastapi import (
    APIRouter,
    HTTPException,
    UploadFile,
    File,
    Form,
    Depends,
)

from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from google import genai

from app.api.auth import get_current_user


# =========================================
# CONFIGURATION
# =========================================

load_dotenv()

logger = logging.getLogger("NEXORA_AI_VOICE")

voice_router = APIRouter(
    prefix="/voice",
    tags=["Voice"],
)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

TRANSCRIPTION_MODEL = os.getenv(
    "GEMINI_TRANSCRIPTION_MODEL",
    "gemini-3.5-flash-lite",
)

TTS_MODEL = os.getenv(
    "GEMINI_TTS_MODEL",
    "gemini-3.8-flash-tts",
)

MAX_AUDIO_SIZE = 15 * 1024 * 1024
MAX_TEXT_LENGTH = 10000

if not GEMINI_API_KEY:
    logger.warning("GEMINI_API_KEY is not configured.")


# =========================================
# GEMINI CLIENT
# =========================================

def get_gemini_client():

    if not GEMINI_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="Gemini API key is not configured.",
        )

    try:
        return genai.Client(
            api_key=GEMINI_API_KEY,
            http_options={
                "api_version": "v1beta",
            },
        )

    except Exception:

        logger.exception(
            "Failed to initialize Gemini client"
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to initialize Gemini service.",
        )


# =========================================
# AUDIO TRANSCRIPTION
# =========================================

@voice_router.post("/transcribe")
async def transcribe_audio(
    audio: UploadFile = File(...),
    language: str = Form("auto"),
    current_user=Depends(get_current_user),
):

    allowed_types = {
        "audio/webm",
        "audio/wav",
        "audio/mpeg",
        "audio/mp3",
        "audio/mp4",
        "audio/m4a",
        "audio/ogg",
        "audio/x-wav",
        "video/webm",
    }

    try:

        if audio.content_type not in allowed_types:
            raise HTTPException(
                status_code=400,
                detail="Unsupported audio format.",
            )

        audio_bytes = await audio.read()

        if not audio_bytes:
            raise HTTPException(
                status_code=400,
                detail="Audio file is empty.",
            )

        if len(audio_bytes) > MAX_AUDIO_SIZE:
            raise HTTPException(
                status_code=413,
                detail="Audio file must be smaller than 15 MB.",
            )

        client = get_gemini_client()

        mime_type = audio.content_type or "audio/webm"

        prompt = """
Transcribe the provided audio accurately.

Instructions:
- Preserve the original spoken language.
- If Gujarati is spoken, write in Gujarati script.
- If Hindi is spoken, write in Devanagari script.
- If English is spoken, write in English.
- Do not translate the spoken words.
- Do not summarize.
- Do not add explanations.
- Return only the transcription.
"""

        response = client.models.generate_content(
            model=TRANSCRIPTION_MODEL,
            contents=[
                prompt,
                {
                    "inline_data": {
                        "mime_type": mime_type,
                        "data": audio_bytes,
                    }
                },
            ],
        )

        transcript = (
            response.text or ""
        ).strip()

        return {
            "success": True,
            "text": transcript,
            "language": language,
        }

    except HTTPException:
        raise

    except Exception:

        logger.exception(
            "Audio transcription failed"
        )

        raise HTTPException(
            status_code=500,
            detail="Audio transcription failed. Please try again.",
        )

    finally:
        await audio.close()


# =========================================
# TEXT TO SPEECH REQUEST MODEL
# =========================================

class SpeakRequest(BaseModel):

    text: str = Field(
        ...,
        min_length=1,
        max_length=MAX_TEXT_LENGTH,
    )

    language: Optional[str] = "auto"


# =========================================
# LANGUAGE DETECTION
# =========================================

def detect_language(text: str) -> str:

    script_counts = {
        "Gujarati": 0,
        "Hindi": 0,
        "Bengali": 0,
        "Punjabi": 0,
        "Tamil": 0,
        "Telugu": 0,
        "Kannada": 0,
        "Malayalam": 0,
        "Thai": 0,
        "Japanese": 0,
        "Korean": 0,
        "Chinese": 0,
        "Urdu": 0,
        "Russian": 0,
    }

    for character in text:

        code = ord(character)

        if 0x0A80 <= code <= 0x0AFF:
            script_counts["Gujarati"] += 1

        elif 0x0900 <= code <= 0x097F:
            script_counts["Hindi"] += 1

        elif 0x0980 <= code <= 0x09FF:
            script_counts["Bengali"] += 1

        elif 0x0A00 <= code <= 0x0A7F:
            script_counts["Punjabi"] += 1

        elif 0x0B80 <= code <= 0x0BFF:
            script_counts["Tamil"] += 1

        elif 0x0C00 <= code <= 0x0C7F:
            script_counts["Telugu"] += 1

        elif 0x0C80 <= code <= 0x0CFF:
            script_counts["Kannada"] += 1

        elif 0x0D00 <= code <= 0x0D7F:
            script_counts["Malayalam"] += 1

        elif 0x0E00 <= code <= 0x0E7F:
            script_counts["Thai"] += 1

        elif (
            0x3040 <= code <= 0x30FF
            or 0x31F0 <= code <= 0x31FF
        ):
            script_counts["Japanese"] += 1

        elif 0xAC00 <= code <= 0xD7AF:
            script_counts["Korean"] += 1

        elif 0x4E00 <= code <= 0x9FFF:
            script_counts["Chinese"] += 1

        elif 0x0600 <= code <= 0x06FF:
            script_counts["Urdu"] += 1

        elif 0x0400 <= code <= 0x04FF:
            script_counts["Russian"] += 1

    detected = max(
        script_counts,
        key=script_counts.get,
    )

    if script_counts[detected] > 0:
        return detected

    return "English"


# =========================================
# TEXT TO SPEECH
# =========================================

@voice_router.post("/speak")
async def speak_text(
    request: SpeakRequest,
    current_user=Depends(get_current_user),
):

    text = request.text.strip()

    if not text:
        raise HTTPException(
            status_code=400,
            detail="Text cannot be empty.",
        )

    if len(text) > MAX_TEXT_LENGTH:
        raise HTTPException(
            status_code=400,
            detail="Text is too long.",
        )

    language = (
        request.language or "auto"
    ).strip()

    if language.lower() == "auto":
        language = detect_language(text)

    language_styles = {
        "Gujarati": (
            "Speak naturally in Gujarati with "
            "clear pronunciation and a natural "
            "Gujarati accent."
        ),

        "Hindi": (
            "Speak naturally in Hindi with "
            "clear pronunciation and a natural "
            "Indian accent."
        ),

        "English": (
            "Speak naturally in English with "
            "clear pronunciation."
        ),

        "Bengali": "Speak naturally in Bengali.",

        "Punjabi": "Speak naturally in Punjabi.",

        "Tamil": "Speak naturally in Tamil.",

        "Telugu": "Speak naturally in Telugu.",

        "Kannada": "Speak naturally in Kannada.",

        "Malayalam": "Speak naturally in Malayalam.",

        "Japanese": "Speak naturally in Japanese.",

        "Korean": "Speak naturally in Korean.",

        "Chinese": "Speak naturally in Chinese.",

        "Urdu": "Speak naturally in Urdu.",

        "Russian": "Speak naturally in Russian.",

        "Thai": "Speak naturally in Thai.",
    }

    speech_style = language_styles.get(
        language,
        "Speak naturally and clearly in the language of the text.",
    )

    try:

        client = get_gemini_client()

        # =================================
        # GEMINI INTERACTIONS TTS API
        # =================================

        interaction = client.interactions.create(

            model=TTS_MODEL,

            input=[
                {
                    "type": "user_input",

                    "content": [
                        {
                            "type": "text",

                            "text": text,

                            "annotations": [
                                {
                                    "type": "speech_metadata",
                                    "style": speech_style,
                                }
                            ],
                        }
                    ],
                }
            ],

            response_format={
                "type": "audio",
            },

            generation_config={
                "speech_config": [
                    {
                        "voice": "Kore",
                    }
                ]
            },
        )

        # =================================
        # EXTRACT AUDIO
        # =================================

        output_audio = interaction.output_audio

        if not output_audio or not output_audio.data:

            logger.error(
                "Gemini returned empty audio. Model: %s",
                TTS_MODEL,
            )

            raise HTTPException(
                status_code=502,
                detail="Gemini did not return audio.",
            )

        audio_data = base64.b64decode(
            output_audio.data
        )

        if not audio_data:

            raise HTTPException(
                status_code=502,
                detail="Generated audio is empty.",
            )

        # =================================
        # RETURN WAV AUDIO
        # =================================

        return StreamingResponse(

            BytesIO(audio_data),

            media_type="audio/wav",

            headers={

                "Content-Disposition": (
                    'inline; filename="nexora-speech.wav"'
                ),

                "Cache-Control": "no-store",

                "X-Content-Type-Options": "nosniff",
            },
        )

    except HTTPException:
        raise

    except Exception:

        logger.exception(
            "Gemini TTS failed. Model: %s",
            TTS_MODEL,
        )

        raise HTTPException(
            status_code=500,
            detail="Speech generation failed. Please try again.",
        )