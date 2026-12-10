import os
import logging
import requests
import time

from typing import Optional
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from google import genai

from app.api.auth import get_current_user
from app.database.db import get_db_connection


load_dotenv()

router = APIRouter(
    prefix="/deep-research",
    tags=["Deep Research"]
)

logger = logging.getLogger(__name__)


# =====================================
# API CONFIGURATION
# =====================================

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")

TAVILY_URL = "https://api.tavily.com/search"

GEMINI_MODELS = [
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite"
]

GEMINI_RETRIES = 2

client = (
    genai.Client(api_key=GEMINI_API_KEY)
    if GEMINI_API_KEY
    else None
)


# =====================================
# REQUEST MODEL
# =====================================

class ResearchRequest(BaseModel):

    question: str = Field(
        ...,
        min_length=3,
        max_length=2000
    )

    depth: str = Field(
        default="advanced"
    )

    chat_id: Optional[int] = None


# =====================================
# CHAT OWNERSHIP VERIFICATION
# =====================================

def verify_chat_ownership(
    chat_id: int,
    user_id: int
):

    if chat_id <= 0:

        raise HTTPException(
            status_code=400,
            detail="Invalid chat ID."
        )

    connection = get_db_connection()

    try:

        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT id
            FROM conversations
            WHERE id = ?
            AND user_id = ?
            """,
            (chat_id, user_id)
        )

        chat = cursor.fetchone()

        if not chat:

            raise HTTPException(
                status_code=404,
                detail="Chat not found."
            )

    finally:

        connection.close()


# =====================================
# GEMINI ERROR CHECK
# =====================================

def is_retryable_error(error):

    error_text = str(error).lower()

    retryable_terms = [
        "503",
        "429",
        "500",
        "502",
        "504",
        "unavailable",
        "resource_exhausted",
        "too many requests",
        "high demand",
        "overloaded",
        "temporarily unavailable",
        "internal server error"
    ]

    return any(
        term in error_text
        for term in retryable_terms
    )


# =====================================
# GEMINI GENERATION WITH RETRY
# =====================================

def generate_with_gemini(prompt: str) -> str:

    if not client:

        raise HTTPException(
            status_code=500,
            detail="GEMINI_API_KEY is missing in .env file."
        )

    errors = []

    for model in GEMINI_MODELS:

        logger.info(
            "Trying Gemini model: %s",
            model
        )

        for attempt in range(GEMINI_RETRIES):

            try:

                response = client.models.generate_content(
                    model=model,
                    contents=prompt
                )

                answer = getattr(
                    response,
                    "text",
                    None
                )

                if not answer:

                    raise ValueError(
                        "Gemini returned an empty response."
                    )

                logger.info(
                    "Gemini response successful using %s",
                    model
                )

                return answer

            except Exception as error:

                errors.append(
                    f"{model}: {str(error)}"
                )

                logger.warning(
                    "Gemini attempt %s failed for %s: %s",
                    attempt + 1,
                    model,
                    error
                )

                if is_retryable_error(error):

                    if attempt < GEMINI_RETRIES - 1:

                        wait_time = 2 ** attempt

                        logger.info(
                            "Retrying Gemini in %s seconds...",
                            wait_time
                        )

                        time.sleep(wait_time)

                    continue

                if (
                    "404" in str(error)
                    or "not_found" in str(error).lower()
                    or "model" in str(error).lower()
                ):
                    break

                logger.exception(
                    "Non-retryable Gemini error"
                )

                raise HTTPException(
                    status_code=502,
                    detail="Gemini API request failed."
                )

    logger.error(
        "All Gemini models failed: %s",
        errors
    )

    raise HTTPException(
        status_code=503,
        detail=(
            "NEXORA Deep Research is temporarily busy. "
            "Both Gemini models are unavailable. "
            "Please try again in a few moments."
        )
    )


# =====================================
# CREATE RESEARCH PLAN
# =====================================

def create_research_plan(question: str):

    prompt = f"""
You are an expert research planner.

Analyze the following research question:

{question}

Create 4 different focused web search queries.

Rules:
- Cover different aspects of the question.
- Include important technical or factual details.
- Avoid duplicate queries.
- Keep queries short and useful.
- Return ONLY a numbered list.
"""

    result = generate_with_gemini(prompt)

    queries = []

    for line in result.splitlines():

        line = line.strip()

        if not line:
            continue

        cleaned = line.lstrip(
            "0123456789.-) "
        ).strip()

        if cleaned:
            queries.append(cleaned)

    return queries[:4]


# =====================================
# TAVILY SEARCH
# =====================================

def search_tavily(
    query: str,
    depth: str = "advanced"
):

    if not TAVILY_API_KEY:

        raise HTTPException(
            status_code=500,
            detail="TAVILY_API_KEY is missing in .env file."
        )

    payload = {

        "api_key": TAVILY_API_KEY,

        "query": query,

        "search_depth": (
            "advanced"
            if depth == "advanced"
            else "basic"
        ),

        "topic": "general",

        "max_results": 5,

        "include_answer": True,

        "include_raw_content": False
    }

    try:

        response = requests.post(
            TAVILY_URL,
            json=payload,
            timeout=35
        )

        response.raise_for_status()

        data = response.json()

        results = []

        for item in data.get("results", []):

            results.append({

                "title": item.get(
                    "title",
                    "Untitled"
                ),

                "url": item.get("url", ""),

                "content": item.get(
                    "content",
                    ""
                ),

                "score": item.get(
                    "score",
                    0
                )
            })

        return {

            "query": query,

            "answer": data.get(
                "answer",
                ""
            ),

            "results": results
        }

    except requests.RequestException:

        logger.exception(
            "Tavily search error."
        )

        return {

            "query": query,

            "answer": "",

            "results": [],

            "error": "Web search request failed."
        }


# =====================================
# REMOVE DUPLICATE SOURCES
# =====================================

def collect_sources(search_results):

    unique_sources = {}

    for search in search_results:

        for item in search.get(
            "results",
            []
        ):

            url = item.get("url")

            if not url:
                continue

            if url not in unique_sources:

                unique_sources[url] = {

                    "title": item.get(
                        "title",
                        "Untitled"
                    ),

                    "url": url,

                    "content": item.get(
                        "content",
                        ""
                    ),

                    "score": item.get(
                        "score",
                        0
                    )
                }

    sources = list(
        unique_sources.values()
    )

    sources.sort(
        key=lambda item: item.get(
            "score",
            0
        ),
        reverse=True
    )

    return sources


# =====================================
# GENERATE FINAL RESEARCH REPORT
# =====================================

def generate_research_report(
    question,
    queries,
    sources
):

    if not sources:

        raise HTTPException(
            status_code=502,
            detail=(
                "No useful web sources were found. "
                "Please try again."
            )
        )

    research_context = ""

    for index, source in enumerate(
        sources,
        start=1
    ):

        research_context += f"""
SOURCE {index}

Title: {source["title"]}

URL: {source["url"]}

Content:
{source["content"]}

-----------------------------------
"""

    prompt = f"""
You are NEXORA AI Deep Research Engine.

Your task is to create a detailed, accurate and useful research report.

ORIGINAL QUESTION:
{question}

RESEARCH QUERIES:
{chr(10).join(queries)}

WEB RESEARCH DATA:
{research_context}

INSTRUCTIONS:

1. Understand the original question carefully.
2. Analyze all provided sources.
3. Combine relevant information.
4. Identify important facts and findings.
5. Explain complex topics in simple language.
6. Compare different viewpoints when sources disagree.
7. Do not invent facts or statistics.
8. Clearly mention when information is uncertain.
9. Use source numbers like [1], [2] for factual claims.
10. Do not create fake references.

REPORT FORMAT:

# Deep Research Report

## 1. Executive Summary

Give a clear overview.

## 2. Introduction

Explain the topic and its background.

## 3. Detailed Research Findings

Explain the important findings in detail.

## 4. Key Insights

List the most important discoveries.

## 5. Analysis

Explain the findings and their implications.

## 6. Limitations

Mention missing, uncertain or conflicting information.

## 7. Conclusion

Provide a clear final conclusion.

## 8. Sources

Mention the source numbers and their titles.

Write a professional, detailed and well-structured report.

Use Markdown formatting.
"""

    return generate_with_gemini(prompt)


# =====================================
# MAIN DEEP RESEARCH ENDPOINT
# =====================================

@router.post("/")
def deep_research(
    request: ResearchRequest,
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]

    question = request.question.strip()

    if not question:

        raise HTTPException(
            status_code=400,
            detail="Research question cannot be empty."
        )

    # VERIFY CHAT OWNERSHIP

    if request.chat_id is not None:

        verify_chat_ownership(
            chat_id=request.chat_id,
            user_id=user_id
        )

    depth = (
        "basic"
        if request.depth.lower() == "basic"
        else "advanced"
    )

    try:

        # STEP 1: CREATE RESEARCH PLAN

        queries = create_research_plan(
            question
        )

        if not queries:

            queries = [question]

        # STEP 2: SEARCH MULTIPLE QUERIES

        search_results = []

        with ThreadPoolExecutor(
            max_workers=4
        ) as executor:

            futures = [

                executor.submit(
                    search_tavily,
                    query,
                    depth
                )

                for query in queries
            ]

            for future in futures:

                result = future.result()

                search_results.append(
                    result
                )

        # STEP 3: COLLECT SOURCES

        sources = collect_sources(
            search_results
        )

        # STEP 4: GENERATE REPORT

        answer = generate_research_report(
            question,
            queries,
            sources
        )

        # STEP 5: RESPONSE

        return {

            "success": True,

            "mode": "deep_research",

            "question": question,

            "chat_id": request.chat_id,

            "research_queries": queries,

            "answer": answer,

            "sources": sources,

            "total_sources": len(sources)
        }

    except HTTPException:

        raise

    except Exception:

        logger.exception(
            "Deep research failed. User ID: %s",
            user_id
        )

        raise HTTPException(
            status_code=500,
            detail="Deep Research failed. Please try again."
        )


# =====================================
# STATUS ENDPOINT
# =====================================

@router.get("/status")
def deep_research_status(
    current_user: dict = Depends(get_current_user)
):

    return {

        "feature": "NEXORA Deep Research",

        "status": (
            "configured"
            if GEMINI_API_KEY and TAVILY_API_KEY
            else "missing_api_keys"
        ),

        "gemini": bool(GEMINI_API_KEY),

        "tavily": bool(TAVILY_API_KEY),

        "primary_model": GEMINI_MODELS[0],

        "fallback_model": GEMINI_MODELS[1],

        "auto_retry": True
    }