import os
import secrets
import subprocess
import sys
from collections.abc import AsyncIterator
from pathlib import Path
from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool


def pytest_configure(config: pytest.Config) -> None:
    test_database_url = os.environ.get(
        "TEST_DATABASE_URL", "postgresql+asyncpg:///antispend_test"
    )
    try:
        url = make_url(test_database_url)
    except ArgumentError:
        raise pytest.UsageError("TEST_DATABASE_URL is not a valid SQLAlchemy URL") from None
    if (
        url.drivername != "postgresql+asyncpg"
        or url.database != "antispend_test"
        or {"database", "dsn"} & url.query.keys()
    ):
        raise pytest.UsageError(
            "TEST_DATABASE_URL must point to the antispend_test database using postgresql+asyncpg"
        )

    env = pytest.MonkeyPatch()
    config.add_cleanup(env.undo)
    env.setenv("DATABASE_URL", test_database_url)
    env.setenv("APP_ENV", "dev")
    env.setenv("JWT_SECRET", secrets.token_urlsafe(32))
    env.setenv("JWT_ALG", "HS256")
    env.setenv("RATE_LIMIT_STORAGE", "memory://")
    env.setenv("SMTP_HOST", "")
    env.setenv("VAPID_PRIVATE_KEY", "")
    env.setenv("OLLAMA_ENABLED", "false")
    env.setenv("PDF_ENABLED", "false")
    env.setenv("ADMIN_EMAILS", "")


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def engine() -> AsyncIterator[AsyncEngine]:
    backend_dir = Path(__file__).resolve().parents[1]
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=backend_dir,
        check=True,
    )

    test_engine = create_async_engine(os.environ["DATABASE_URL"], poolclass=NullPool)
    try:
        yield test_engine
    finally:
        await test_engine.dispose()


@pytest.fixture
async def db(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    async with engine.connect() as connection:
        transaction = await connection.begin()
        try:
            async with AsyncSession(
                bind=connection,
                expire_on_commit=False,
                join_transaction_mode="create_savepoint",
            ) as session:
                yield session
        finally:
            await transaction.rollback()


@pytest.fixture
async def client(db: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[AsyncClient]:
    from app.db import get_db
    from app.main import app
    from app.rate_limit import limiter

    limiter.reset()

    async def override_get_db() -> AsyncIterator[AsyncSession]:
        yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as test_client:
        yield test_client


@pytest.fixture
async def auth_client(client: AsyncClient, db: AsyncSession) -> AsyncIterator[AsyncClient]:
    from app.main import app
    from app.services.entitlements import ensure_plans

    await ensure_plans(db)
    link = await client.post(
        "/api/v1/auth/magic-link/request",
        json={"email": f"test-{uuid4().hex}@example.com"},
    )
    link.raise_for_status()
    login = await client.post(
        "/api/v1/auth/magic-link/consume",
        json={"token": link.json()["dev_token"]},
    )
    login.raise_for_status()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url=client.base_url,
        headers={"Authorization": f"Bearer {login.json()['access_token']}"},
    ) as authenticated_client:
        yield authenticated_client
