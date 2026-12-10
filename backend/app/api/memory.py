from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel, Field

from app.database.db import get_db_connection
from app.api.auth import get_current_user

router = APIRouter(
    prefix="/memories",
    tags=["Memory Management"]
)


# =====================================
# REQUEST MODELS
# =====================================

class MemoryCreate(BaseModel):
    memory: str = Field(..., min_length=1, max_length=5000)
    category: str = Field(default="general", max_length=50)


class MemoryUpdate(BaseModel):
    memory: str = Field(..., min_length=1, max_length=5000)
    category: str = Field(default="general", max_length=50)


# =====================================
# GET USER MEMORIES
# =====================================

@router.get("/")
def get_all_memories(
    category: str | None = Query(default=None),
    current_user=Depends(get_current_user)
):

    conn = get_db_connection()

    try:
        if category:
            memories = conn.execute(
                """
                SELECT id, memory, category, created_at, updated_at
                FROM memories
                WHERE user_id = ? AND category = ?
                ORDER BY id DESC
                """,
                (current_user["id"], category)
            ).fetchall()

        else:
            memories = conn.execute(
                """
                SELECT id, memory, category, created_at, updated_at
                FROM memories
                WHERE user_id = ?
                ORDER BY id DESC
                """,
                (current_user["id"],)
            ).fetchall()

        return {
            "status": "success",
            "total": len(memories),
            "memories": [dict(item) for item in memories]
        }

    finally:
        conn.close()


# =====================================
# CREATE MEMORY
# =====================================

@router.post("/")
def create_memory(
    request: MemoryCreate,
    current_user=Depends(get_current_user)
):

    memory = request.memory.strip()
    category = request.category.strip() or "general"

    if not memory:
        raise HTTPException(
            status_code=400,
            detail="Memory cannot be empty!"
        )

    conn = get_db_connection()

    try:
        existing = conn.execute(
            """
            SELECT id
            FROM memories
            WHERE user_id = ? AND memory = ?
            """,
            (current_user["id"], memory)
        ).fetchone()

        if existing:
            raise HTTPException(
                status_code=409,
                detail="Memory already exists!"
            )

        cursor = conn.execute(
            """
            INSERT INTO memories (memory, category, user_id)
            VALUES (?, ?, ?)
            """,
            (memory, category, current_user["id"])
        )

        conn.commit()

        return {
            "status": "success",
            "memory_id": cursor.lastrowid,
            "memory": memory,
            "category": category,
            "message": "Memory created successfully!"
        }

    except HTTPException:
        raise

    except Exception as error:
        conn.rollback()

        if "UNIQUE constraint failed" in str(error):
            raise HTTPException(
                status_code=409,
                detail="This memory already exists!"
            )

        raise

    finally:
        conn.close()


# =====================================
# UPDATE OWN MEMORY
# =====================================

@router.put("/{memory_id}")
def update_memory(
    memory_id: int,
    request: MemoryUpdate,
    current_user=Depends(get_current_user)
):

    new_memory = request.memory.strip()
    category = request.category.strip() or "general"

    if not new_memory:
        raise HTTPException(
            status_code=400,
            detail="Memory cannot be empty!"
        )

    conn = get_db_connection()

    try:
        existing = conn.execute(
            """
            SELECT id
            FROM memories
            WHERE id = ? AND user_id = ?
            """,
            (memory_id, current_user["id"])
        ).fetchone()

        if not existing:
            raise HTTPException(
                status_code=404,
                detail="Memory not found!"
            )

        try:
            conn.execute(
                """
                UPDATE memories
                SET memory = ?,
                    category = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND user_id = ?
                """,
                (
                    new_memory,
                    category,
                    memory_id,
                    current_user["id"]
                )
            )

            conn.commit()

        except Exception as error:

            if "UNIQUE constraint failed" in str(error):
                raise HTTPException(
                    status_code=409,
                    detail="This memory already exists!"
                )

            raise

        return {
            "status": "success",
            "message": "Memory updated successfully!"
        }

    finally:
        conn.close()


# =====================================
# DELETE OWN MEMORY
# =====================================

@router.delete("/{memory_id}")
def delete_memory(
    memory_id: int,
    current_user=Depends(get_current_user)
):

    conn = get_db_connection()

    try:
        cursor = conn.execute(
            """
            DELETE FROM memories
            WHERE id = ? AND user_id = ?
            """,
            (memory_id, current_user["id"])
        )

        conn.commit()

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Memory not found!"
            )

        return {
            "status": "success",
            "message": "Memory deleted successfully!"
        }

    finally:
        conn.close()


# =====================================
# DELETE ALL OWN MEMORIES
# =====================================

@router.delete("/")
def clear_all_memories(
    current_user=Depends(get_current_user)
):

    conn = get_db_connection()

    try:
        cursor = conn.execute(
            """
            DELETE FROM memories
            WHERE user_id = ?
            """,
            (current_user["id"],)
        )

        conn.commit()

        return {
            "status": "success",
            "deleted": cursor.rowcount,
            "message": "Your memories deleted successfully!"
        }

    finally:
        conn.close()