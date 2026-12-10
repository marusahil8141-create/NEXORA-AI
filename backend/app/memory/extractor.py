import os
import json
import re
import logging

from dotenv import load_dotenv
from google import genai

from app.database.db import save_memory

load_dotenv()

logger = logging.getLogger("NEXORA_AI_MEMORY")

API_KEY = os.getenv("GEMINI_API_KEY")

client = genai.Client(api_key=API_KEY) if API_KEY else None


# =====================================
# SENSITIVE INFORMATION PROTECTION
# =====================================

SENSITIVE_PATTERNS = [
    r"\bpassword\b",
    r"\bpasswd\b",
    r"\botp\b",
    r"\bapi[_ -]?key\b",
    r"\bsecret[_ -]?key\b",
    r"\bcredit card\b",
    r"\bdebit card\b",
    r"\bbank account\b",
    r"\baadhaar\b",
    r"\bpan card\b",
    r"\bcvv\b",
    r"\bprivate key\b",
    r"\btoken\b",
    r"\b\d{12}\b",
]


# =====================================
# ALLOWED MEMORY CATEGORIES
# =====================================

ALLOWED_CATEGORIES = {
    "personal",
    "education",
    "career",
    "interests",
    "preferences",
    "goals",
    "projects",
    "general",
}


# =====================================
# BASIC MEMORY PATTERNS
# =====================================

MEMORY_PATTERNS = [

    # English
    r"my name is .+",
    r"i live in .+",
    r"i am studying .+",
    r"i study .+",
    r"i work as .+",
    r"my favorite .+",
    r"i prefer .+",
    r"my goal is .+",
    r"i want to become .+",
    r"remember that .+",

    # Roman Gujarati
    r"maru naam .+",
    r"hu .+ rahu chu",
    r"hu .+ bhan[u]? chu",
    r"mane .+ game chhe",
    r"maru goal .+",
    r"mare .+ banvu chhe",
    r"yaad rakhjo .+",

    # Hindi
    r"mera naam .+",
    r"main .+ rehta hoon",
    r"main .+ padhta hoon",
    r"mujhe .+ pasand hai",
    r"mera goal .+",
    r"mujhe .+ banna hai",
]


# =====================================
# CHECK SENSITIVE INFORMATION
# =====================================

def contains_sensitive_information(text: str) -> bool:

    for pattern in SENSITIVE_PATTERNS:

        if re.search(
            pattern,
            text,
            re.IGNORECASE
        ):
            return True

    return False


# =====================================
# CHECK MEMORY CANDIDATE
# =====================================

def is_memory_candidate(text: str) -> bool:

    for pattern in MEMORY_PATTERNS:

        if re.search(
            pattern,
            text,
            re.IGNORECASE
        ):
            return True

    return False


# =====================================
# SAVE USER-SPECIFIC MEMORY
# =====================================

def save_user_memory(
    memory: str,
    category: str,
    user_id: int
) -> bool:

    if not user_id or not memory:
        return False

    memory = memory.strip()

    category = (category or "general").strip().lower()

    if not memory:
        return False

    if contains_sensitive_information(memory):
        return False

    if category not in ALLOWED_CATEGORIES:
        category = "general"

    try:

        save_memory(
            memory=memory,
            category=category,
            user_id=user_id
        )

        logger.info(
            "User memory processed successfully. User ID: %s",
            user_id
        )

        return True

    except Exception:

        logger.exception(
            "Failed to save user memory. User ID: %s",
            user_id
        )

        return False


# =====================================
# BASIC MEMORY EXTRACTION
# =====================================

def basic_memory_extraction(
    text: str,
    user_id: int
) -> bool:

    if not user_id:
        return False

    if not is_memory_candidate(text):
        return False

    return save_user_memory(
        memory=text,
        category="personal",
        user_id=user_id
    )


# =====================================
# GEMINI SMART MEMORY EXTRACTION
# =====================================

def smart_memory_extraction(
    text: str,
    user_id: int
) -> bool:

    if not user_id:
        return False

    if not client:
        return basic_memory_extraction(
            text,
            user_id
        )

    prompt = f"""
You are NEXORA AI's memory extraction system.

Analyze the user's message and identify useful,
stable information that the user explicitly shares.

Possible categories:
- personal
- education
- career
- interests
- preferences
- goals
- projects
- general

RULES:
1. Extract only explicitly stated facts.
2. Never invent information.
3. Ignore temporary statements.
4. Ignore questions and hypothetical examples.
5. Ignore passwords, OTPs, API keys and secrets.
6. Do not extract sensitive personal information.
7. If there is no useful memory, return an empty array.
8. Keep each memory short and meaningful.
9. Support Gujarati, Hindi and English.
10. Extract only information about the user.
11. Never extract information about another person as the user's memory.

Return ONLY valid JSON:

{{
    "memories": [
        {{
            "memory": "User is studying computer engineering",
            "category": "education"
        }}
    ]
}}

If no memory exists:

{{
    "memories": []
}}

USER MESSAGE:
{text}
"""

    try:

        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
            config={
                "response_mime_type": "application/json"
            }
        )

        if not response.text:
            return False

        result = json.loads(response.text)

        memories = result.get("memories", [])

        if not isinstance(memories, list):
            return False

        saved = False

        for item in memories:

            if not isinstance(item, dict):
                continue

            memory = item.get("memory", "")

            if not isinstance(memory, str):
                continue

            memory = memory.strip()

            category = item.get(
                "category",
                "general"
            )

            if not isinstance(category, str):
                category = "general"

            if not memory:
                continue

            if contains_sensitive_information(memory):
                continue

            if save_user_memory(
                memory=memory,
                category=category,
                user_id=user_id
            ):
                saved = True

        return saved

    except Exception:

        logger.exception(
            "Smart memory extraction failed."
        )

        return basic_memory_extraction(
            text,
            user_id
        )


# =====================================
# MAIN MEMORY EXTRACTION FUNCTION
# =====================================

def extract_memory(
    message: str,
    user_id: int
) -> bool:

    if not user_id or not message:
        return False

    text = message.strip()

    if not text:
        return False

    if contains_sensitive_information(text):

        logger.info(
            "Sensitive information ignored during memory extraction."
        )

        return False

    return smart_memory_extraction(
        text,
        user_id
    )