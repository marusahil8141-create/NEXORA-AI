import os
import base64
import logging
import requests

from io import BytesIO
from PIL import Image, ImageOps, UnidentifiedImageError

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    Form,
    HTTPException,
    Depends,
)

from google import genai
from dotenv import load_dotenv

from app.api.auth import get_current_user

from app.database.image_billing import (
    reserve_image_credit,
    complete_image_reservation,
    release_image_reservation,
)


# =====================================
# CONFIGURATION
# =====================================

load_dotenv()

logger = logging.getLogger("NEXORA_IMAGE")

router = APIRouter(
    prefix="/image",
    tags=["Image AI"],
)


# =====================================
# GEMINI CONFIG
# =====================================

GEMINI_API_KEY = (
    os.getenv("GEMINI_API_KEY") or ""
).strip()

gemini_client = (
    genai.Client(api_key=GEMINI_API_KEY)
    if GEMINI_API_KEY
    else None
)


# =====================================
# CLOUDFLARE CONFIG
# =====================================

CLOUDFLARE_ACCOUNT_ID = (
    os.getenv("CLOUDFLARE_ACCOUNT_ID") or ""
).strip()

CLOUDFLARE_API_TOKEN = (
    os.getenv("CLOUDFLARE_API_TOKEN") or ""
).strip()

CLOUDFLARE_MODEL = (
    "@cf/black-forest-labs/flux-1-schnell"
)

CLOUDFLARE_REFERENCE_MODEL = (
    "@cf/black-forest-labs/flux-2-klein-9b"
)


# =====================================
# CONSTANTS
# =====================================

ALLOWED_IMAGE_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
}

MAX_IMAGE_SIZE = 10 * 1024 * 1024
MAX_PROMPT_LENGTH = 2000
MAX_REFERENCE_IMAGES = 4

REFERENCE_MAX_DIMENSION = 511


# =====================================
# IMAGE HELPERS
# =====================================

async def read_uploaded_image(file: UploadFile) -> bytes:

    if file.content_type not in ALLOWED_IMAGE_TYPES:

        raise HTTPException(
            status_code=400,
            detail="Only JPG, PNG and WEBP images are allowed.",
        )

    image_bytes = await file.read(
        MAX_IMAGE_SIZE + 1
    )

    if not image_bytes:

        raise HTTPException(
            status_code=400,
            detail="Uploaded image is empty.",
        )

    if len(image_bytes) > MAX_IMAGE_SIZE:

        raise HTTPException(
            status_code=413,
            detail="Each image must be smaller than 10 MB.",
        )

    return image_bytes


def prepare_reference_image(
    image_bytes: bytes,
) -> bytes:

    try:

        with Image.open(
            BytesIO(image_bytes)
        ) as source:

            image = ImageOps.exif_transpose(
                source
            )

            image.load()

            if image.mode != "RGB":

                if image.mode in ("RGBA", "LA") or (
                    image.mode == "P"
                    and "transparency" in image.info
                ):

                    rgba = image.convert("RGBA")

                    background = Image.new(
                        "RGB",
                        rgba.size,
                        (255, 255, 255),
                    )

                    background.paste(
                        rgba,
                        mask=rgba.getchannel("A"),
                    )

                    image = background

                else:

                    image = image.convert("RGB")

            image.thumbnail(
                (
                    REFERENCE_MAX_DIMENSION,
                    REFERENCE_MAX_DIMENSION,
                ),
                Image.Resampling.LANCZOS,
            )

            output = BytesIO()

            image.save(
                output,
                format="PNG",
                optimize=True,
            )

            return output.getvalue()

    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
    ):

        raise HTTPException(
            status_code=400,
            detail="One of the reference files is not a valid image.",
        )


def extract_cloudflare_image(
    data: dict,
) -> str | None:

    result = data.get("result")

    if isinstance(result, dict):

        image = result.get("image")

        if isinstance(image, str):
            return image

    if isinstance(result, str):
        return result

    return None


# =====================================
# IMAGE ANALYSIS
# FREE FEATURE - NO BILLING
# =====================================

@router.post("/analyze")
async def analyze_image(
    file: UploadFile = File(...),
    question: str = Form(
        "Describe this image in detail."
    ),
    current_user: dict = Depends(
        get_current_user
    ),
):

    user_id = current_user["id"]

    try:

        if not gemini_client:

            raise HTTPException(
                status_code=500,
                detail="Gemini API configuration is missing.",
            )

        question = question.strip()

        if not question:

            raise HTTPException(
                status_code=400,
                detail="Please enter a question about the image.",
            )

        if len(question) > MAX_PROMPT_LENGTH:

            raise HTTPException(
                status_code=400,
                detail="Question must be less than 2000 characters.",
            )

        image_bytes = await read_uploaded_image(
            file
        )

        image_base64 = base64.b64encode(
            image_bytes
        ).decode("utf-8")

        analysis_prompt = f"""
You are NEXORA AI, an intelligent image analysis assistant.

Analyze the uploaded image carefully.

User Question:
{question}

Instructions:
1. Describe the image accurately.
2. Identify visible objects and details.
3. Read visible text if possible.
4. Explain charts, diagrams and screenshots.
5. Support Gujarati, Hindi and English.
6. Never invent details that are not visible.
7. Answer in the same language as the user's question.
"""

        interaction = gemini_client.interactions.create(
            model="gemini-3.5-flash-lite",
            input=[
                {
                    "type": "text",
                    "text": analysis_prompt,
                },
                {
                    "type": "image",
                    "data": image_base64,
                    "mime_type": file.content_type,
                },
            ],
        )

        answer = getattr(
            interaction,
            "output_text",
            None,
        )

        if not answer:

            raise HTTPException(
                status_code=502,
                detail="Unable to analyze this image.",
            )

        logger.info(
            "Image analyzed successfully for user %s",
            user_id,
        )

        return {
            "success": True,
            "filename": file.filename,
            "answer": answer,
        }

    except HTTPException:

        raise

    except Exception:

        logger.exception(
            "Image analysis failed for user %s",
            user_id,
        )

        raise HTTPException(
            status_code=500,
            detail="Image analysis failed. Please try again.",
        )

    finally:

        await file.close()


# =====================================
# IMAGE GENERATION
# FIRST IMAGE FREE
# NEXT IMAGES ₹2 EACH
# =====================================

@router.post("/generate")
async def generate_image(
    prompt: str = Form(...),
    reference_images: list[UploadFile] = File(
        default=[]
    ),
    current_user: dict = Depends(
        get_current_user
    ),
):

    user_id = current_user["id"]

    reservation_id = None

    try:

        # ---------------------------------
        # CONFIGURATION VALIDATION
        # ---------------------------------

        if not CLOUDFLARE_ACCOUNT_ID:

            raise HTTPException(
                status_code=500,
                detail="Cloudflare Account ID is missing.",
            )

        if not CLOUDFLARE_API_TOKEN:

            raise HTTPException(
                status_code=500,
                detail="Cloudflare API Token is missing.",
            )

        # ---------------------------------
        # PROMPT VALIDATION
        # ---------------------------------

        prompt = prompt.strip()

        if not prompt:

            raise HTTPException(
                status_code=400,
                detail="Please enter an image prompt.",
            )

        if len(prompt) > MAX_PROMPT_LENGTH:

            raise HTTPException(
                status_code=400,
                detail="Prompt must be less than 2000 characters.",
            )

        # ---------------------------------
        # REFERENCE VALIDATION
        # ---------------------------------

        if len(reference_images) > MAX_REFERENCE_IMAGES:

            raise HTTPException(
                status_code=400,
                detail="You can upload a maximum of 4 reference images.",
            )

        # ---------------------------------
        # CLOUDFLARE API
        # ---------------------------------

        api_url = (
            "https://api.cloudflare.com/client/v4/accounts/"
            f"{CLOUDFLARE_ACCOUNT_ID}/ai/run/"
        )

        # Token is stripped again before use.
        api_token = CLOUDFLARE_API_TOKEN.strip()

        headers = {
            "Authorization": f"Bearer {api_token}",
        }

        # ---------------------------------
        # PREPARE REFERENCE IMAGES
        # ---------------------------------

        files = []

        if reference_images:

            for index, uploaded_file in enumerate(
                reference_images
            ):

                original_bytes = await read_uploaded_image(
                    uploaded_file
                )

                prepared_bytes = prepare_reference_image(
                    original_bytes
                )

                files.append(
                    (
                        f"input_image_{index}",
                        (
                            f"reference_{index}.png",
                            prepared_bytes,
                            "image/png",
                        ),
                    )
                )

        # ---------------------------------
        # RESERVE IMAGE CREDIT
        # ---------------------------------

        try:

            reservation = reserve_image_credit(
                user_id
            )

            reservation_id = reservation[
                "reservation_id"
            ]

        except ValueError as exc:

            raise HTTPException(
                status_code=402,
                detail=str(exc),
            )

        # ---------------------------------
        # REFERENCE IMAGE GENERATION
        # ---------------------------------

        if reference_images:

            model = CLOUDFLARE_REFERENCE_MODEL

            response = requests.post(
                f"{api_url}{model}",
                headers=headers,
                data={
                    "prompt": prompt,
                    "width": "1024",
                    "height": "1024",
                },
                files=files,
                timeout=180,
            )

        # ---------------------------------
        # TEXT TO IMAGE GENERATION
        # ---------------------------------

        else:

            model = CLOUDFLARE_MODEL

            response = requests.post(
                f"{api_url}{model}",
                headers={
                    **headers,
                    "Content-Type": "application/json",
                },
                json={
                    "prompt": prompt,
                    "steps": 4,
                },
                timeout=120,
            )

        # ---------------------------------
        # CLOUDFLARE RESPONSE
        # ---------------------------------

        try:

            data = response.json()

        except ValueError:

            data = {}

        if not response.ok:

            logger.error(
                "Cloudflare returned HTTP %s for user %s: %s",
                response.status_code,
                user_id,
                str(data)[:1500],
            )

            raise HTTPException(
                status_code=502,
                detail=(
                    "Cloudflare image generation failed. "
                    "Check API credentials, model access and usage limits."
                ),
            )

        image_base64 = extract_cloudflare_image(
            data
        )

        if not image_base64:

            logger.error(
                "Cloudflare returned no image for user %s: %s",
                user_id,
                str(data)[:1000],
            )

            raise HTTPException(
                status_code=502,
                detail="Cloudflare did not return a generated image.",
            )

        # ---------------------------------
        # COMPLETE PAYMENT RESERVATION
        # ---------------------------------

        complete_image_reservation(
            reservation_id,
            user_id,
        )

        reservation_id = None

        # ---------------------------------
        # SUCCESS
        # ---------------------------------

        logger.info(
            "Image generated successfully for user %s. References: %s",
            user_id,
            len(reference_images),
        )

        return {
            "success": True,
            "message": (
                "Reference-based image generated successfully!"
                if reference_images
                else "Image generated successfully!"
            ),
            "prompt": prompt,
            "image": image_base64,
            "mime_type": "image/png",
            "reference_count": len(reference_images),
            "model": model,
        }

    except HTTPException:

        raise

    except requests.exceptions.Timeout:

        logger.exception(
            "Cloudflare image generation timed out for user %s",
            user_id,
        )

        raise HTTPException(
            status_code=504,
            detail="Image generation timed out. Please try again.",
        )

    except requests.exceptions.RequestException:

        logger.exception(
            "Cloudflare connection failed for user %s",
            user_id,
        )

        raise HTTPException(
            status_code=502,
            detail="Unable to connect to Cloudflare.",
        )

    except Exception:

        logger.exception(
            "Image generation failed for user %s",
            user_id,
        )

        raise HTTPException(
            status_code=500,
            detail="Image generation failed. Please try again.",
        )

    finally:

        # ---------------------------------
        # RELEASE CREDIT ON FAILURE
        # ---------------------------------

        if reservation_id:

            try:

                release_image_reservation(
                    reservation_id,
                    user_id,
                )

            except Exception:

                logger.exception(
                    "Failed to release image credit for user %s",
                    user_id,
                )

        # ---------------------------------
        # CLOSE UPLOADED FILES
        # ---------------------------------

        for uploaded_file in reference_images:

            try:

                await uploaded_file.close()

            except Exception:

                logger.exception(
                    "Failed to close uploaded image."
                )
