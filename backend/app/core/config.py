import os
from pathlib import Path
from dotenv import load_dotenv

# =====================================
# ENVIRONMENT CONFIGURATION
# =====================================

BACKEND_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BACKEND_DIR / ".env")

ENVIRONMENT = os.getenv("ENVIRONMENT", "development").lower()

IS_PRODUCTION = ENVIRONMENT == "production"

# =====================================
# SECURITY CONFIGURATION
# =====================================

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "")
JWT_ALGORITHM = "HS256"

ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7

# =====================================
# DATABASE CONFIGURATION
# =====================================

DATABASE_URL = os.getenv("DATABASE_URL", "")

# Existing SQLite database remains unchanged for now.
DATABASE_PATH = os.getenv(
    "DATABASE_PATH",
    str(BACKEND_DIR / "data" / "nexora.db")
)

# =====================================
# AI CONFIGURATION
# =====================================

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)

GEMINI_FALLBACK_MODELS = os.getenv(
    "GEMINI_FALLBACK_MODELS",
    ""
)

# =====================================
# GOOGLE CONFIGURATION
# =====================================

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI", "")

# =====================================
# GITHUB CONFIGURATION
# =====================================

GITHUB_CLIENT_ID = os.getenv("GITHUB_CLIENT_ID", "")
GITHUB_CLIENT_SECRET = os.getenv("GITHUB_CLIENT_SECRET", "")

# =====================================
# WEB SEARCH
# =====================================

TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")

# =====================================
# CLOUDFLARE CONFIGURATION
# =====================================

CLOUDFLARE_ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID", "")
CLOUDFLARE_API_TOKEN = os.getenv("CLOUDFLARE_API_TOKEN", "")

# =====================================
# ADMIN CONFIGURATION
# =====================================

NEXORA_ADMIN_EMAILS = [
    email.strip().lower()
    for email in os.getenv("NEXORA_ADMIN_EMAILS", "").split(",")
    if email.strip()
]

# =====================================
# CORS CONFIGURATION
# =====================================

FRONTEND_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000"
    ).split(",")
    if origin.strip()
]

# =====================================
# OTHER CONFIGURATION
# =====================================

ADB_PATH = os.getenv("ADB_PATH", "")

print(f"NEXORA Environment: {ENVIRONMENT}")

# =====================================
# SUPABASE CONFIGURATION
# =====================================

SUPABASE_URL = os.getenv("SUPABASE_URL", "")

SUPABASE_PUBLISHABLE_KEY = os.getenv(
    "SUPABASE_PUBLISHABLE_KEY", ""
)

SUPABASE_SECRET_KEY = os.getenv(
    "SUPABASE_SECRET_KEY", ""
)