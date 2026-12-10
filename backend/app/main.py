from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# =====================================
# CENTRAL CONFIGURATION
# =====================================

from app.core.config import FRONTEND_ORIGINS


# =====================================
# API ROUTERS
# =====================================

from app.api.chat import router as chat_router
from app.api.history import router as history_router
from app.api.memory import router as memory_router
from app.api.voice import voice_router

from app.api.pdf import router as pdf_router
from app.api.image import router as image_router
from app.api.web_search import router as web_search_router
from app.api.actions import router as actions_router
from app.api.library import router as library_router
from app.api.deep_research import router as deep_research_router
from app.api.gmail import router as gmail_router
from app.api.github import router as github_router
from app.api.knowledge import router as knowledge_router

from app.api.auth import router as auth_router
from app.api.image_billing import router as image_billing_router
from app.api.documentation import router as documentation_router


# =====================================
# DATABASE
# =====================================

from app.database.db import init_db
from app.database.image_billing import init_image_billing_db


# =====================================
# APPLICATION LIFESPAN
# =====================================

@asynccontextmanager
async def lifespan(app: FastAPI):

    print("=====================================")
    print("Starting NEXORA AI...")
    print("=====================================")

    init_db()
    print("NEXORA Database Connected Successfully!")

    init_image_billing_db()
    print("NEXORA Image Billing Database Ready!")

    print("-------------------------------------")
    print("All API Routers Registered Successfully!")

    print("=====================================")
    print("NEXORA AI Started Successfully!")
    print("=====================================")

    try:
        yield
    finally:
        print("=====================================")
        print("NEXORA AI Server Stopped!")
        print("=====================================")


# =====================================
# FASTAPI APPLICATION
# =====================================

app = FastAPI(
    title="NEXORA AI",
    description="Next Generation Human-Like AI Agent",
    version="2.9.0",
    lifespan=lifespan,
)


# =====================================
# PRODUCTION CORS CONFIGURATION
# =====================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =====================================
# REGISTER API ROUTERS
# =====================================

app.include_router(chat_router)
app.include_router(history_router)
app.include_router(memory_router)

app.include_router(voice_router)

app.include_router(pdf_router)
app.include_router(image_router)
app.include_router(web_search_router)
app.include_router(actions_router)
app.include_router(library_router)
app.include_router(deep_research_router)
app.include_router(gmail_router)
app.include_router(github_router)
app.include_router(knowledge_router)

app.include_router(auth_router)
app.include_router(image_billing_router)
app.include_router(documentation_router)


# =====================================
# HOME ROUTE
# =====================================

@app.get("/")
async def home():
    return {
        "project": "NEXORA AI",
        "version": "2.9.0",
        "status": "Online",
        "message": "Welcome to NEXORA AI!",
    }


# =====================================
# HEALTH CHECK
# =====================================

@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "database": "connected",
    }


# =====================================
# WEB SEARCH STATUS
# =====================================

@app.get("/web-search/status")
async def web_search_status():
    return {
        "feature": "Tavily Web Search",
        "status": "configured",
    }


# =====================================
# KNOWLEDGE BASE STATUS
# =====================================

@app.get("/knowledge/status")
async def knowledge_status():
    return {
        "feature": "NEXORA Knowledge Base",
        "status": "active",
    }


# =====================================
# IMAGE BILLING STATUS
# =====================================

@app.get("/billing/system-status")
async def image_billing_system_status():
    return {
        "feature": "NEXORA Image Billing",
        "status": "active",
        "free_images": 1,
        "image_price": 2,
        "currency": "INR",
    }