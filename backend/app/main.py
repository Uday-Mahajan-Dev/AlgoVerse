import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.core.firebase import initialize_firebase

logger = logging.getLogger(__name__)

if not settings.effective_gemini_api_key:
    logger.error("Startup Error: GEMINI_API_KEY (or AI_API_KEY) is not configured! AI Tutor hints will use deterministic fallbacks.")

initialize_firebase()


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not settings.effective_gemini_api_key:
        logger.error("Startup Error: GEMINI_API_KEY is not configured! AI Tutor hints will use deterministic fallbacks.")
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    debug=settings.DEBUG,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    SessionMiddleware,
    secret_key=settings.SECRET_KEY,
    same_site="lax",
    https_only=False,
)


app.include_router(
    api_router,
    prefix=settings.API_V1_PREFIX,
)


@app.get("/health")
def health():
    return {
        "status": "ok"
    }


@app.get("/")
def root():
    return {
        "message": "Welcome to AlgoVerse API"
    }
