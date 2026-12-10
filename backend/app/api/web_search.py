import os
import requests

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv

from app.database.db import get_db_connection, save_message

load_dotenv()

router = APIRouter(
    prefix="/web-search",
    tags=["Web Search"]
)

TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")
TAVILY_URL = "https://api.tavily.com/search"


class SearchRequest(BaseModel):
    question: str
    chat_id: int | None = None


# CREATE SEARCH CHAT
def create_search_chat(title: str):

    conn = get_db_connection()

    try:
        cursor = conn.execute(
            """
            INSERT INTO conversations (title)
            VALUES (?)
            """,
            (title[:50],)
        )

        conn.commit()

        return cursor.lastrowid

    finally:
        conn.close()


# WEB SEARCH API
@router.post("/")
def web_search(request: SearchRequest):

    if not TAVILY_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="Tavily API key is missing."
        )

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Please enter a search question."
        )

    # CHECK OR CREATE CHAT
    chat_id = request.chat_id

    if chat_id is not None:

        conn = get_db_connection()

        try:
            chat = conn.execute(
                """
                SELECT id
                FROM conversations
                WHERE id = ?
                """,
                (chat_id,)
            ).fetchone()

        finally:
            conn.close()

        if not chat:
            raise HTTPException(
                status_code=404,
                detail="Chat not found."
            )

    else:
        chat_id = create_search_chat(question)

    # SAVE USER QUESTION
    save_message(
        chat_id,
        "user",
        question
    )

    try:

        # TAVILY SEARCH
        response = requests.post(
            TAVILY_URL,
            json={
                "api_key": TAVILY_API_KEY,
                "query": question,
                "search_depth": "advanced",
                "include_answer": True,
                "max_results": 7
            },
            timeout=30
        )

        response.raise_for_status()

        data = response.json()

        # FORMAT SOURCES
        sources = []

        for result in data.get("results", []):

            sources.append({
                "title": result.get("title") or "Untitled",
                "url": result.get("url") or "",
                "content": result.get("content") or ""
            })

        # GET ANSWER
        answer = data.get("answer") or "No direct answer found."

        # SAVE ANSWER AND SOURCES
        save_message(
            chat_id,
            "assistant",
            answer,
            sources=sources
        )

        return {
            "success": True,
            "chat_id": chat_id,
            "question": question,
            "answer": answer,
            "sources": sources
        }

    except requests.exceptions.Timeout:

        raise HTTPException(
            status_code=504,
            detail="Web Search timed out. Please try again."
        )

    except requests.exceptions.RequestException as error:

        print("TAVILY SEARCH ERROR:", error)

        raise HTTPException(
            status_code=502,
            detail="Unable to connect to Tavily Web Search."
        )