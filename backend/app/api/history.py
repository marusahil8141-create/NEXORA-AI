import json
from typing import Literal

from fastapi import APIRouter, HTTPException, Depends, Path
from pydantic import BaseModel, Field, field_validator

from app.database.db import get_db_connection
from app.api.auth import get_current_user


router = APIRouter(prefix="/chats", tags=["Chat History"])


# =====================================
# REQUEST MODELS
# =====================================

class ChatCreate(BaseModel):
    title: str = Field(
        default="New Chat",
        min_length=1,
        max_length=200
    )

    @field_validator("title")
    @classmethod
    def validate_title(cls, value):
        value = value.strip()

        if not value:
            return "New Chat"

        return value


class MessageCreate(BaseModel):
    role: Literal["user", "assistant"]

    content: str = Field(
        min_length=1,
        max_length=20000
    )

    @field_validator("content")
    @classmethod
    def validate_content(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Message content cannot be empty.")

        return value


# =====================================
# OWNERSHIP CHECK
# =====================================

def verify_chat_owner(conn, chat_id: int, user_id: int):

    chat = conn.execute(
        """
        SELECT id, title, user_id
        FROM conversations
        WHERE id = ? AND user_id = ?
        """,
        (chat_id, user_id)
    ).fetchone()

    if not chat:
        raise HTTPException(
            status_code=404,
            detail="Chat not found"
        )

    return chat


# =====================================
# CREATE CHAT
# =====================================

@router.post("/")
def create_chat(
    request: ChatCreate,
    current_user=Depends(get_current_user)
):

    conn = get_db_connection()

    try:
        cursor = conn.execute(
            """
            INSERT INTO conversations (title, user_id)
            VALUES (?, ?)
            """,
            (request.title, current_user["id"])
        )

        chat_id = cursor.lastrowid
        conn.commit()

        return {
            "success": True,
            "chat_id": chat_id,
            "message": "Chat created successfully!"
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# =====================================
# GET CURRENT USER CHATS
# =====================================

@router.get("/")
def get_chats(
    current_user=Depends(get_current_user)
):

    conn = get_db_connection()

    try:
        chats = conn.execute(
            """
            SELECT *
            FROM conversations
            WHERE user_id = ?
            ORDER BY id DESC
            """,
            (current_user["id"],)
        ).fetchall()

        return {
            "success": True,
            "chats": [dict(chat) for chat in chats]
        }

    finally:
        conn.close()


# =====================================
# GET SINGLE CHAT
# =====================================

@router.get("/{chat_id}")
def get_chat(
    chat_id: int = Path(..., gt=0),
    current_user=Depends(get_current_user)
):

    conn = get_db_connection()

    try:
        chat = verify_chat_owner(
            conn,
            chat_id,
            current_user["id"]
        )

        messages = conn.execute(
            """
            SELECT *
            FROM messages
            WHERE conversation_id = ?
            ORDER BY id ASC
            """,
            (chat_id,)
        ).fetchall()

        formatted_messages = []

        for msg in messages:

            message = dict(msg)
            sources = message.get("sources")

            try:
                message["sources"] = (
                    json.loads(sources) if sources else []
                )
            except (json.JSONDecodeError, TypeError):
                message["sources"] = []

            formatted_messages.append(message)

        return {
            "success": True,
            "chat": dict(chat),
            "messages": formatted_messages
        }

    finally:
        conn.close()


# =====================================
# ADD MESSAGE
# =====================================

@router.post("/{chat_id}/messages")
def add_message(
    request: MessageCreate,
    chat_id: int = Path(..., gt=0),
    current_user=Depends(get_current_user)
):

    conn = get_db_connection()

    try:
        verify_chat_owner(
            conn,
            chat_id,
            current_user["id"]
        )

        cursor = conn.execute(
            """
            INSERT INTO messages (
                conversation_id,
                role,
                content
            )
            VALUES (?, ?, ?)
            """,
            (
                chat_id,
                request.role,
                request.content
            )
        )

        message_id = cursor.lastrowid
        conn.commit()

        return {
            "success": True,
            "message_id": message_id,
            "message": "Message saved successfully!"
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# =====================================
# DELETE CHAT
# =====================================

@router.delete("/{chat_id}")
def delete_chat(
    chat_id: int = Path(..., gt=0),
    current_user=Depends(get_current_user)
):

    conn = get_db_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        verify_chat_owner(
            conn,
            chat_id,
            current_user["id"]
        )

        # Delete messages belonging to this conversation.
        conn.execute(
            """
            DELETE FROM messages
            WHERE conversation_id = ?
            """,
            (chat_id,)
        )

        # Delete only the authenticated user's conversation.
        conn.execute(
            """
            DELETE FROM conversations
            WHERE id = ? AND user_id = ?
            """,
            (chat_id, current_user["id"])
        )

        conn.commit()

        return {
            "success": True,
            "message": "Chat deleted successfully!"
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()