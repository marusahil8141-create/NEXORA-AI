import logging
import re
from typing import List

from app.database.db import (
    get_db_connection,
    save_knowledge_document_with_chunks,
    search_knowledge_chunks,
)

logger = logging.getLogger("NEXORA_KNOWLEDGE")


# =====================================
# SENSITIVE DATA MASKING
# =====================================

def mask_sensitive_data(text: str) -> str:

    if not text:
        return ""

    # EMAIL
    text = re.sub(
        r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
        "[EMAIL REDACTED]",
        text,
        flags=re.IGNORECASE
    )

    # AADHAAR NUMBER
    text = re.sub(
        r"((?:aadhaar|aadhar)\s*(?:number|no\.?)?\s*[:\-]?\s*)"
        r"(?:\d[\s-]*){11}\d",
        r"\1[AADHAAR REDACTED]",
        text,
        flags=re.IGNORECASE
    )

    # PAN NUMBER
    text = re.sub(
        r"\b[A-Z]{5}\d{4}[A-Z]\b",
        "[PAN REDACTED]",
        text,
        flags=re.IGNORECASE
    )

    # MOBILE NUMBER
    text = re.sub(
        r"(?<!\d)[6-9](?:[\s-]*\d){9}(?!\d)",
        "[PHONE REDACTED]",
        text
    )

    # DATE OF BIRTH
    text = re.sub(
        r"((?:date\s*of\s*birth|dob|જન્મ તારીખ)\s*[:\-]?\s*)"
        r"(?:\d[\s/-]*){7}\d",
        r"\1[DATE REDACTED]",
        text,
        flags=re.IGNORECASE
    )

    return text


# =====================================
# TEXT CHUNKING
# =====================================

def chunk_text(
    text: str,
    chunk_size: int = 1000,
    overlap: int = 150
) -> List[str]:

    if not text or not text.strip():
        return []

    if chunk_size <= 0:
        raise ValueError(
            "chunk_size must be greater than zero."
        )

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            "Invalid overlap value."
        )

    text = text.strip()

    chunks = []
    start = 0

    while start < len(text):

        end = start + chunk_size

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break

        start = end - overlap

    return chunks


# =====================================
# INGEST TEXT - ATOMIC SAVE
# =====================================

def ingest_text(
    title: str,
    text: str,
    user_id: int,
    source: str = "manual"
):

    if not user_id:
        raise ValueError(
            "Authentication required."
        )

    if not title or not title.strip():
        raise ValueError(
            "Document title is required."
        )

    if not text or not text.strip():
        raise ValueError(
            "Document text is empty."
        )

    # MASK SENSITIVE DATA
    safe_text = mask_sensitive_data(text)

    chunks = chunk_text(safe_text)

    if not chunks:
        raise ValueError(
            "No chunks generated."
        )

    metadata = {
        "total_chunks": len(chunks),
        "character_count": len(safe_text),
        "sensitive_data_masking": True
    }

    try:

        # DOCUMENT + CHUNKS SAVED ATOMICALLY
        document_id = save_knowledge_document_with_chunks(
            title=title.strip(),
            chunks=chunks,
            source=source,
            status="processed",
            metadata=metadata,
            user_id=user_id
        )

        if not document_id:
            raise RuntimeError(
                "Failed to save knowledge document."
            )

    except Exception:

        logger.exception(
            "Knowledge ingestion failed for user %s",
            user_id
        )

        raise

    return {
        "success": True,
        "document_id": document_id,
        "title": title.strip(),
        "total_chunks": len(chunks),
        "sensitive_data_masking": True,
        "message": (
            "Document securely added to your Knowledge Base."
        )
    }


# =====================================
# VERIFY DOCUMENT OWNERSHIP
# =====================================

def verify_document_owner(
    document_id: int,
    user_id: int
) -> bool:

    if not document_id or not user_id:
        return False

    conn = get_db_connection()

    try:

        document = conn.execute(
            """
            SELECT id
            FROM knowledge_documents
            WHERE id = ?
            AND user_id = ?
            """,
            (document_id, user_id)
        ).fetchone()

        return document is not None

    finally:
        conn.close()


# =====================================
# REMASK ONE EXISTING DOCUMENT
# =====================================

def remask_existing_document(
    document_id: int,
    user_id: int
):

    if not verify_document_owner(document_id, user_id):
        return {
            "success": False,
            "message": "Knowledge document not found."
        }

    conn = get_db_connection()

    try:

        rows = conn.execute(
            """
            SELECT kc.id, kc.content
            FROM knowledge_chunks kc
            INNER JOIN knowledge_documents kd
                ON kd.id = kc.document_id
            WHERE kd.id = ?
            AND kd.user_id = ?
            """,
            (document_id, user_id)
        ).fetchall()

        updated = 0

        for row in rows:

            safe_content = mask_sensitive_data(
                row["content"]
            )

            conn.execute(
                """
                UPDATE knowledge_chunks
                SET content = ?
                WHERE id = ?
                AND document_id = ?
                """,
                (
                    safe_content,
                    row["id"],
                    document_id
                )
            )

            updated += 1

        conn.commit()

        return {
            "success": True,
            "document_id": document_id,
            "updated_chunks": updated,
            "message": (
                "Your document chunks remasked successfully."
            )
        }

    except Exception:

        conn.rollback()

        logger.exception(
            "Document remasking failed for user %s",
            user_id
        )

        raise

    finally:
        conn.close()


# =====================================
# REMASK ALL USER DOCUMENTS
# =====================================

def remask_all_documents(user_id: int):

    if not user_id:
        raise ValueError(
            "Authentication required."
        )

    conn = get_db_connection()

    try:

        documents = conn.execute(
            """
            SELECT id
            FROM knowledge_documents
            WHERE user_id = ?
            """,
            (user_id,)
        ).fetchall()

        total_documents = 0
        total_chunks = 0

        for document in documents:

            document_id = document["id"]

            rows = conn.execute(
                """
                SELECT kc.id, kc.content
                FROM knowledge_chunks kc
                INNER JOIN knowledge_documents kd
                    ON kd.id = kc.document_id
                WHERE kd.id = ?
                AND kd.user_id = ?
                """,
                (document_id, user_id)
            ).fetchall()

            for row in rows:

                safe_content = mask_sensitive_data(
                    row["content"]
                )

                conn.execute(
                    """
                    UPDATE knowledge_chunks
                    SET content = ?
                    WHERE id = ?
                    AND document_id = ?
                    """,
                    (
                        safe_content,
                        row["id"],
                        document_id
                    )
                )

                total_chunks += 1

            total_documents += 1

        conn.commit()

        return {
            "success": True,
            "total_documents": total_documents,
            "total_chunks": total_chunks,
            "message": (
                "Your documents remasked successfully."
            )
        }

    except Exception:

        conn.rollback()

        logger.exception(
            "Document remasking failed for user %s",
            user_id
        )

        raise

    finally:
        conn.close()


# =====================================
# SEARCH KNOWLEDGE - USER SPECIFIC
# =====================================

def search_knowledge(
    query: str,
    user_id: int,
    limit: int = 5
):

    if not user_id:
        return []

    if not query or not query.strip():
        return []

    return search_knowledge_chunks(
        query=query.strip(),
        limit=limit,
        user_id=user_id
    )


# =====================================
# BUILD KNOWLEDGE CONTEXT
# =====================================

def build_knowledge_context(
    query: str,
    user_id: int,
    limit: int = 5
):

    if not user_id:
        return ""

    results = search_knowledge(
        query=query,
        user_id=user_id,
        limit=limit
    )

    if not results:
        return ""

    context_parts = []

    for item in results:

        context_parts.append(
            f"Document: {item.get('title', 'Knowledge Document')}\n"
            f"Content: {item.get('content', '')}"
        )

    return "\n\n".join(context_parts)