from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.chat import router as chat_router

app = FastAPI(
    title="NEXORA AI",
    description="Next Generation Human-Like AI Agent",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router)


@app.get("/")
async def home():
    return {
        "project": "NEXORA AI",
        "status": "Online",
        "message": "Welcome to NEXORA AI!"
    }


@app.get("/health")
async def health():
    return {"status": "healthy"}