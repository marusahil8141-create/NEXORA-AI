from fastapi import (
    APIRouter,
    UploadFile,
    File,
    Form,
    HTTPException,
    Depends
)

from pypdf import PdfReader
from google import genai
from dotenv import load_dotenv

from app.knowledge.processor import ingest_text
from app.api.auth import get_current_user

from io import BytesIO
import os
import base64
import logging


# =====================================
# CONFIGURATION
# =====================================

load_dotenv()

router = APIRouter(
    prefix="/pdf",
    tags=["PDF Analysis"]
)

logger = logging.getLogger("NEXORA_PDF")

API_KEY = os.getenv("GEMINI_API_KEY")

client = (
    genai.Client(api_key=API_KEY)
    if API_KEY
    else None
)

MAX_PDF_SIZE = 15 * 1024 * 1024


# =====================================
# PDF ANALYSIS
# =====================================

@router.post("/analyze")
async def analyze_pdf(
    file: UploadFile = File(...),
    question: str = Form(
        "Summarize this PDF and explain its important points."
    ),
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    try:

        # CHECK GEMINI CONFIGURATION

        if not client:

            raise HTTPException(
                status_code=500,
                detail="Gemini API configuration is missing."
            )

        # CHECK PDF FILE

        if (
            not file.filename
            or not file.filename.lower().endswith(".pdf")
        ):

            raise HTTPException(
                status_code=400,
                detail="Only PDF files are allowed."
            )

        # VALIDATE QUESTION

        question = question.strip()

        if not question:

            raise HTTPException(
                status_code=400,
                detail="Please enter a question about the PDF."
            )

        if len(question) > 2000:

            raise HTTPException(
                status_code=400,
                detail="Question must be less than 2000 characters."
            )

        # READ PDF

        pdf_bytes = await file.read(
            MAX_PDF_SIZE + 1
        )

        if not pdf_bytes:

            raise HTTPException(
                status_code=400,
                detail="Uploaded PDF is empty."
            )

        # FILE SIZE LIMIT

        if len(pdf_bytes) > MAX_PDF_SIZE:

            raise HTTPException(
                status_code=413,
                detail="PDF size must be less than 15 MB."
            )

        # CHECK PDF FORMAT

        if not pdf_bytes.startswith(b"%PDF-"):

            raise HTTPException(
                status_code=400,
                detail="Invalid PDF file."
            )

        # =================================
        # EXTRACT PDF TEXT
        # =================================

        extracted_text = ""
        total_pages = 0

        try:

            reader = PdfReader(
                BytesIO(pdf_bytes)
            )

            if reader.is_encrypted:

                raise HTTPException(
                    status_code=400,
                    detail="Password-protected PDFs are not supported."
                )

            total_pages = len(reader.pages)

            if total_pages > 500:

                raise HTTPException(
                    status_code=413,
                    detail="PDF cannot contain more than 500 pages."
                )

            page_texts = []

            for page in reader.pages:

                page_texts.append(
                    page.extract_text() or ""
                )

            extracted_text = "\n\n".join(
                page_texts
            ).strip()

        except HTTPException:
            raise

        except Exception:

            logger.exception(
                "PDF text extraction failed for user %s",
                user_id
            )

            # Gemini will still attempt PDF analysis.

        # =================================
        # CONVERT PDF TO BASE64
        # =================================

        pdf_base64 = base64.b64encode(
            pdf_bytes
        ).decode("utf-8")

        # =================================
        # AI PROMPT
        # =================================

        prompt = f"""
You are NEXORA AI, an advanced intelligent PDF analysis assistant.

Your task is to carefully read and analyze the complete uploaded PDF.

IMPORTANT INSTRUCTIONS:

1. Read all pages of the PDF.
2. Recognize text from scanned pages and images using OCR capabilities.
3. Support Gujarati, Hindi and English languages.
4. If the PDF contains Gujarati text, understand it accurately.
5. Extract important information, definitions and key concepts.
6. Do not invent information that is not present in the PDF.
7. If some text is unclear, mention that clearly.
8. Preserve important names, dates, numbers and facts.
9. Organize the answer using headings and bullet points.

USER QUESTION:

{question}

RESPONSE FORMAT:

- Document Overview
- Detailed Explanation
- Important Points
- Key Definitions
- Important Facts and Figures
- Final Summary

Answer in the same language as the user's question.
"""

        # =================================
        # SEND PDF TO GEMINI
        # =================================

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

        # =================================
        # GET AI RESPONSE
        # =================================

        answer = getattr(
            interaction,
            "output_text",
            None
        )

        if not answer:

            raise HTTPException(
                status_code=502,
                detail="Gemini could not generate a PDF analysis."
            )

        # =================================
        # KNOWLEDGE BASE INGESTION
        # USER-SPECIFIC
        # =================================

        knowledge_result = {
            "success": False,
            "message": "No extractable text found in PDF."
        }

        if extracted_text:

            try:

                knowledge_result = ingest_text(
                    title=file.filename,
                    text=extracted_text,
                    source="pdf",
                    user_id=user_id
                )

            except Exception:

                logger.exception(
                    "PDF Knowledge Base ingestion failed for user %s",
                    user_id
                )

                knowledge_result = {
                    "success": False,
                    "message": (
                        "PDF analyzed, but Knowledge Base ingestion failed."
                    )
                }

        # =================================
        # SUCCESS RESPONSE
        # =================================

        logger.info(
            "PDF analyzed successfully for user %s",
            user_id
        )

        return {
            "success": True,
            "filename": file.filename,
            "pages": total_pages,
            "answer": answer,
            "knowledge_base": knowledge_result
        }

    except HTTPException:
        raise

    except Exception:

        logger.exception(
            "PDF analysis failed for user %s",
            user_id
        )

        raise HTTPException(
            status_code=500,
            detail="PDF analysis failed. Please try again."
        )

    finally:

        await file.close()