from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel, Field

from app.api.auth import get_current_user

from app.knowledge.processor import (
    ingest_text,
    search_knowledge,
    remask_existing_document
)

from app.database.db import get_knowledge_documents


# =====================================
# ROUTER
# =====================================

router = APIRouter(
    prefix="/knowledge",
    tags=["NEXORA Knowledge Base"]
)


# =====================================
# REQUEST MODEL
# =====================================

class KnowledgeDocumentRequest(BaseModel):

    title: str = Field(
        ...,
        min_length=1,
        max_length=250
    )

    text: str = Field(
        ...,
        min_length=1
    )

    source: str = Field(
        default="manual",
        max_length=100
    )


# =====================================
# ADD KNOWLEDGE DOCUMENT
# =====================================

@router.post("/documents")
def add_knowledge_document(
    request: KnowledgeDocumentRequest,
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    try:

        return ingest_text(
            title=request.title,
            text=request.text,
            source=request.source,
            user_id=user_id
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:

        raise HTTPException(
            status_code=500,
            detail="Knowledge document processing failed."
        )


# =====================================
# GET USER'S KNOWLEDGE DOCUMENTS
# =====================================

@router.get("/documents")
def list_knowledge_documents(
    limit: int = Query(
        default=100,
        ge=1,
        le=500
    ),
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    try:

        documents = get_knowledge_documents(
            limit=limit,
            user_id=user_id
        )

        return {
            "success": True,
            "total": len(documents),
            "documents": documents
        }

    except Exception:

        raise HTTPException(
            status_code=500,
            detail="Unable to fetch your knowledge documents."
        )


# =====================================
# SEARCH USER'S KNOWLEDGE
# =====================================

@router.get("/search")
def search_knowledge_api(
    q: str = Query(
        ...,
        min_length=1
    ),

    limit: int = Query(
        default=5,
        ge=1,
        le=20
    ),

    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    try:

        results = search_knowledge(
            query=q,
            limit=limit,
            user_id=user_id
        )

        return {
            "success": True,
            "query": q,
            "total": len(results),
            "results": results
        }

    except Exception:

        raise HTTPException(
            status_code=500,
            detail="Knowledge search failed."
        )


# =====================================
# REMASK USER'S DOCUMENT
# =====================================

@router.post("/documents/{document_id}/remask")
def remask_document(
    document_id: int,
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    if document_id <= 0:

        raise HTTPException(
            status_code=400,
            detail="Invalid document ID."
        )

    try:

        result = remask_existing_document(
            document_id=document_id,
            user_id=user_id
        )

        if not result.get("success"):

            raise HTTPException(
                status_code=404,
                detail="Knowledge document not found."
            )

        return result

    except HTTPException:

        raise

    except Exception:

        raise HTTPException(
            status_code=500,
            detail="Document remasking failed."
        )


# =====================================
# USER KNOWLEDGE BASE STATUS
# =====================================

@router.get("/status")
def knowledge_status(
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    try:

        documents = get_knowledge_documents(
            limit=500,
            user_id=user_id
        )

        return {
            "success": True,
            "feature": "NEXORA Knowledge Base",
            "status": "active",
            "total_documents": len(documents)
        }

    except Exception:

        raise HTTPException(
            status_code=500,
            detail="Knowledge Base status unavailable."
        )