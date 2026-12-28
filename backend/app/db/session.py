import os
import sys
from urllib.parse import urlparse
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings


def is_test_environment() -> bool:
    """Detect if running under a test runner (unittest, pytest, or ALGOVERSE_TEST_MODE)."""
    if os.getenv("ALGOVERSE_TEST_MODE") == "1":
        return True
    if "pytest" in sys.modules:
        return True
    if "unittest" in sys.modules:
        return True
    for arg in sys.argv:
        arg_lower = arg.lower()
        if "unittest" in arg_lower or "pytest" in arg_lower or "discover" in arg_lower:
            return True
    return False


def enforce_test_db_guard() -> str:
    """Ensure tests only run against TEST_DATABASE_URL and never against remote Supabase."""
    test_db_url = os.getenv("TEST_DATABASE_URL")
    if not test_db_url or not test_db_url.strip():
        raise RuntimeError(
            "\n"
            "====================================================================================\n"
            "REFUSING TO RUN TESTS: TEST_DATABASE_URL is not set.\n"
            "Tests must NOT run against the default or production database (DATABASE_URL).\n"
            "\n"
            "To run tests locally against a Docker Postgres instance:\n"
            "  1. Start container:\n"
            "     docker run -d --name algoverse-testdb -e POSTGRES_PASSWORD=postgres -p 5433:5432 postgres:16\n"
            "  2. Set environment variable:\n"
            "     TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5433/postgres\n"
            "====================================================================================\n"
        )

    test_db_url = test_db_url.strip()
    parsed = urlparse(test_db_url)
    host = (parsed.hostname or "").lower()

    if ("supabase.com" in host or "supabase.co" in host) and os.getenv("ALLOW_TEST_ON_REMOTE") != "1":
        raise RuntimeError(
            "\n"
            "====================================================================================\n"
            f"REFUSING TO RUN TESTS: TEST_DATABASE_URL points to Supabase host '{host}'.\n"
            "Running automated tests against remote Supabase is blocked to prevent data corruption\n"
            "and production pollution. Set ALLOW_TEST_ON_REMOTE=1 explicitly if this is intentional.\n"
            "====================================================================================\n"
        )
    return test_db_url


def create_db_engine(db_url: str):
    connect_args = {}
    if "pooler" in db_url or "6543" in db_url:
        connect_args["prepare_threshold"] = None

    return create_engine(
        db_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
        pool_recycle=300,
        connect_args=connect_args,
    )


if is_test_environment():
    effective_url = enforce_test_db_guard()
    settings.DATABASE_URL = effective_url
    settings.TEST_DATABASE_URL = effective_url
else:
    effective_url = settings.DATABASE_URL

engine = create_db_engine(effective_url)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)
