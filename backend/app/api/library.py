import uuid
import os
import base64
import logging
import re

from pathlib import Path

from pypdf import PdfReader

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    HTTPException,
    Depends
)

from fastapi.responses import FileResponse

from dotenv import load_dotenv
from google import genai

from app.api.auth import get_current_user

from app.database.db import (
    save_library_file,
    get_library_files,
    get_library_file,
    delete_library_file,
    link_library_file_to_knowledge
)

from app.knowledge.processor import ingest_text


# ==========================================
# CONFIGURATION
# ==========================================

load_dotenv()

logger = logging.getLogger("NEXORA_LIBRARY")

router = APIRouter(
    prefix="/library",
    tags=["Library"]
)

API_KEY = os.getenv("GEMINI_API_KEY")

client = genai.Client(api_key=API_KEY) if API_KEY else None


# ==========================================
# LIBRARY STORAGE
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[2]

LIBRARY_DIR = BASE_DIR / "uploads" / "library"

LIBRARY_DIR.mkdir(
    parents=True,
    exist_ok=True
)

MAX_FILE_SIZE = 25 * 1024 * 1024

ALLOWED_EXTENSIONS = {
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".gif"
}


# ==========================================
# USER STORAGE DIRECTORY
# ==========================================

def get_user_library_dir(user_id: int) -> Path:

    if not user_id:
        raise ValueError("Invalid user ID.")

    user_dir = LIBRARY_DIR / str(user_id)

    user_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    return user_dir.resolve()


# ==========================================
# SENSITIVE DATA MASKING
# ==========================================

def mask_sensitive_data(text: str):

    if not text:
        return text, []

    masked_fields = []

    # EMAIL

    email_pattern = re.compile(
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
    )

    text, count = email_pattern.subn(
        "[EMAIL MASKED]",
        text
    )

    if count:
        masked_fields.append("email")

    # AADHAAR

    aadhaar_pattern = re.compile(
        r"(?<!\d)(\d{4})[\s-]?(\d{4})[\s-]?(\d{4})(?!\d)"
    )

    text, count = aadhaar_pattern.subn(
        lambda match: "XXXX XXXX " + match.group(3),
        text
    )

    if count:
        masked_fields.append("aadhaar")

    # INDIAN MOBILE

    mobile_pattern = re.compile(
        r"(?<!\d)(?:\+91[\s-]?)?([6-9]\d{4})[\s-]?(\d{5})(?!\d)"
    )

    text, count = mobile_pattern.subn(
        lambda match: "XXXXXX" + match.group(2)[-4:],
        text
    )

    if count:
        masked_fields.append("mobile")

    # PAN

    pan_pattern = re.compile(
        r"\b[A-Z]{5}\d{4}[A-Z]\b",
        re.IGNORECASE
    )

    text, count = pan_pattern.subn(
        lambda match: "XXXXX" + match.group(0)[5:9] + "X",
        text
    )

    if count:
        masked_fields.append("pan")

    # DOB

    dob_pattern = re.compile(
        r"((?:date\s+of\s+birth|dob|જન્મ\s*તારીખ|જન્મતારીખ)"
        r"\s*[:\-]?\s*)"
        r"(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
        re.IGNORECASE
    )

    text, count = dob_pattern.subn(
        r"\1[DATE OF BIRTH MASKED]",
        text
    )

    if count:
        masked_fields.append("date_of_birth")

    # ADDRESS

    address_pattern = re.compile(
        r"((?:address|સરનામું|રહેઠાણ)"
        r"\s*[:\-]\s*)[^\r\n]+",
        re.IGNORECASE
    )

    text, count = address_pattern.subn(
        r"\1[ADDRESS MASKED]",
        text
    )

    if count:
        masked_fields.append("address")

    return text, masked_fields


# ==========================================
# EXTRACT PDF TEXT + GEMINI OCR
# ==========================================

def extract_pdf_text(file_path: Path):

    try:

        reader = PdfReader(str(file_path))

        total_pages = len(reader.pages)

        page_texts = []

        for page in reader.pages:

            page_text = page.extract_text() or ""

            page_texts.append(page_text)

        extracted_text = "\n\n".join(
            page_texts
        ).strip()

        if extracted_text:

            return extracted_text, total_pages

        if not client:

            logger.error(
                "Gemini API key is missing."
            )

            return "", total_pages

        pdf_bytes = file_path.read_bytes()

        pdf_base64 = base64.b64encode(
            pdf_bytes
        ).decode("utf-8")

        prompt = """
You are NEXORA AI, an advanced multilingual OCR system.

Extract all readable text from every page of this PDF.

IMPORTANT INSTRUCTIONS:

1. Read every page carefully.
2. Recognize text from scanned pages and images.
3. Support Gujarati, Hindi and English.
4. Preserve original language and wording.
5. Preserve headings, paragraphs and formatting where possible.
6. Preserve names, dates, numbers and important facts.
7. Do not summarize or translate.
8. Do not invent missing information.
9. If text is unclear, mention it.
10. Extract as much readable text as possible.

Return only the extracted document text.
"""

        interaction = client.interactions.create(
            model="gemini-3.5-flash-lite",
            input=[
                {
                    "type": "text",
                    "text": prompt
                },
                {
                    "type": "document",
                    "data": pdf_base64,
                    "mime_type": "application/pdf"
                }
            ]
        )

        ocr_text = getattr(
            interaction,
            "output_text",
            None
        )

        if ocr_text and ocr_text.strip():

            logger.info(
                "Gemini OCR completed successfully."
            )

            return ocr_text.strip(), total_pages

        logger.warning(
            "Gemini OCR returned empty text."
        )

        return "", total_pages

    except Exception:

        logger.exception(
            "PDF extraction/OCR failed."
        )

        return "", 0


# ==========================================
# UPLOAD FILE
# ==========================================

@router.post("/upload")
async def upload_library_file(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    original_name = Path(
        file.filename or "file"
    ).name

    extension = Path(
        original_name
    ).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:

        raise HTTPException(
            status_code=400,
            detail="Only PDF and image files are allowed."
        )

    stored_filename = (
        f"{uuid.uuid4().hex}{extension}"
    )

    user_dir = get_user_library_dir(user_id)

    file_path = user_dir / stored_filename

    file_size = 0

    library_file_id = None

    try:

        # =====================================
        # SAVE ORIGINAL FILE
        # =====================================

        with open(file_path, "wb") as destination:

            while True:

                chunk = await file.read(
                    1024 * 1024
                )

                if not chunk:
                    break

                file_size += len(chunk)

                if file_size > MAX_FILE_SIZE:

                    raise HTTPException(
                        status_code=413,
                        detail="File size must be less than 25 MB."
                    )

                destination.write(chunk)

        mime_type = (
            file.content_type
            or "application/octet-stream"
        )

        # =====================================
        # SAVE LIBRARY DATABASE RECORD
        # =====================================

        library_file_id = save_library_file(
            filename=original_name,
            stored_filename=stored_filename,
            file_path=str(file_path),
            mime_type=mime_type,
            file_size=file_size,
            user_id=user_id
        )

        if not library_file_id:

            raise RuntimeError(
                "Could not save file information."
            )

        # =====================================
        # KNOWLEDGE EXTRACTION
        # =====================================

        knowledge_result = {
            "success": False,
            "message": "Knowledge extraction is only available for PDF files."
        }

        total_pages = 0

        masked_fields = []

        if extension == ".pdf":

            extracted_text, total_pages = extract_pdf_text(
                file_path
            )

            if extracted_text:

                try:

                    safe_text, masked_fields = mask_sensitive_data(
                        extracted_text
                    )

                    logger.info(
                        "Sensitive data masking completed."
                    )

                    # =====================================
                    # INGEST INTO KNOWLEDGE BASE
                    # =====================================

                    knowledge_result = ingest_text(
                        title=original_name,
                        text=safe_text,
                        source="library_pdf",
                        user_id=user_id
                    )

                    # =====================================
                    # LINK LIBRARY FILE + KNOWLEDGE DOCUMENT
                    # =====================================

                    if (
                        isinstance(knowledge_result, dict)
                        and knowledge_result.get("success")
                    ):

                        document_id = knowledge_result.get(
                            "document_id"
                        )

                        if document_id:

                            linked = link_library_file_to_knowledge(
                                file_id=library_file_id,
                                document_id=document_id,
                                user_id=user_id
                            )

                            if linked:

                                knowledge_result["library_file_id"] = (
                                    library_file_id
                                )

                                knowledge_result["linked"] = True

                                logger.info(
                                    "Library file linked with Knowledge Document. "
                                    "File ID: %s, Document ID: %s, User ID: %s",
                                    library_file_id,
                                    document_id,
                                    user_id
                                )

                            else:

                                knowledge_result["linked"] = False

                                logger.error(
                                    "Knowledge Document created but Library linking failed. "
                                    "File ID: %s, Document ID: %s, User ID: %s",
                                    library_file_id,
                                    document_id,
                                    user_id
                                )

                                knowledge_result["message"] = (
                                    "Knowledge extraction completed, "
                                    "but Library synchronization failed."
                                )

                        else:

                            knowledge_result["linked"] = False

                            logger.error(
                                "Knowledge ingestion did not return document_id."
                            )

                    else:

                        logger.warning(
                            "Knowledge ingestion was unsuccessful for file %s.",
                            library_file_id
                        )

                    logger.info(
                        "PDF Knowledge Base processing completed. User ID: %s",
                        user_id
                    )

                except Exception:

                    logger.exception(
                        "Knowledge Base ingestion or linking failed."
                    )

                    knowledge_result = {
                        "success": False,
                        "linked": False,
                        "message": (
                            "PDF uploaded, but Knowledge Base "
                            "processing failed."
                        )
                    }

            else:

                knowledge_result = {
                    "success": False,
                    "linked": False,
                    "message": (
                        "No readable text found. "
                        "OCR could not extract text."
                    )
                }

        # =====================================
        # RESPONSE
        # =====================================

        return {
            "success": True,
            "message": "File uploaded successfully!",

            "library_file_id": library_file_id,

            "filename": original_name,

            "file_size": file_size,

            "pages": total_pages,

            "security": {
                "sensitive_data_masking": True,
                "masked_fields": masked_fields,
                "original_pdf_preserved": True
            },

            "knowledge_base": knowledge_result
        }

    except HTTPException:

        if file_path.exists():
            file_path.unlink()

        raise

    except Exception:

        logger.exception(
            "Library upload failed for user %s.",
            user_id
        )

        if file_path.exists():
            file_path.unlink()

        raise HTTPException(
            status_code=500,
            detail="Library upload failed."
        )

    finally:

        await file.close()


# ==========================================
# GET USER'S LIBRARY FILES
# ==========================================

@router.get("/")
async def get_library(
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    try:

        files = get_library_files(
            limit=100,
            user_id=user_id
        )

        return {
            "success": True,

            "total": len(files),

            "files": [
                dict(item)
                for item in files
            ]
        }

    except Exception:

        logger.exception(
            "Could not load library for user %s.",
            user_id
        )

        raise HTTPException(
            status_code=500,
            detail="Could not load your library."
        )


# ==========================================
# DOWNLOAD / OPEN FILE
# ==========================================

@router.get("/{file_id}/download")
async def download_library_file(
    file_id: int,
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    if file_id <= 0:

        raise HTTPException(
            status_code=400,
            detail="Invalid file ID."
        )

    # FETCH ONLY USER'S OWN FILE

    file_data = get_library_file(
        file_id,
        user_id=user_id
    )

    if not file_data:

        raise HTTPException(
            status_code=404,
            detail="File not found."
        )

    file_path = Path(
        file_data["file_path"]
    ).resolve()

    # EXTRA PATH SECURITY

    user_dir = get_user_library_dir(user_id)

    if not file_path.is_relative_to(user_dir):

        logger.warning(
            "Blocked invalid library path for user %s.",
            user_id
        )

        raise HTTPException(
            status_code=403,
            detail="Access denied."
        )

    if not file_path.is_file():

        raise HTTPException(
            status_code=404,
            detail="Stored file does not exist."
        )

    return FileResponse(
        path=file_path,
        filename=file_data["filename"],
        media_type=(
            file_data.get("mime_type")
            or "application/octet-stream"
        )
    )


# ==========================================
# DELETE USER'S FILE
# ==========================================

@router.delete("/{file_id}")
async def remove_library_file(
    file_id: int,
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    if file_id <= 0:

        raise HTTPException(
            status_code=400,
            detail="Invalid file ID."
        )

    # =====================================
    # FETCH ONLY USER'S OWN FILE
    # =====================================

    file_data = get_library_file(
        file_id,
        user_id=user_id
    )

    if not file_data:

        raise HTTPException(
            status_code=404,
            detail="File not found."
        )

    file_path = Path(
        file_data["file_path"]
    ).resolve()

    user_dir = get_user_library_dir(user_id)

    if not file_path.is_relative_to(user_dir):

        raise HTTPException(
            status_code=403,
            detail="Access denied."
        )

    try:

        # =====================================
        # DELETE DATABASE RECORD + KNOWLEDGE DOC
        # =====================================

        deleted = delete_library_file(
            file_id,
            user_id=user_id
        )

        if not deleted:

            raise HTTPException(
                status_code=404,
                detail="File not found."
            )

        # =====================================
        # DELETE ORIGINAL FILE FROM STORAGE
        # =====================================

        if file_path.is_file():

            try:

                file_path.unlink()

            except OSError:

                logger.exception(
                    "Database record deleted, but physical file cleanup failed. "
                    "File ID: %s",
                    file_id
                )

        return {
            "success": True,
            "message": (
                "File, linked Knowledge Document "
                "and its chunks deleted successfully!"
            )
        }

    except HTTPException:

        raise

    except Exception:

        logger.exception(
            "Library deletion failed for user %s.",
            user_id
        )

        raise HTTPException(
            status_code=500,
            detail="File deletion failed."
        )
