"""Общие фикстуры pytest для всего бэкенда SellerKit AI."""

from __future__ import annotations

import asyncio
import io
import os
from collections.abc import AsyncIterator, Iterator

import pytest
import pytest_asyncio
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings, load_settings
from app.db import create_engine, create_session_factory
from app.migrations import create_all


def _build_test_settings() -> Settings:
    """Собирает Settings без обязательного BOT_TOKEN — для unit-тестов."""
    os.environ.setdefault("BOT_TOKEN", "test-token-not-used")
    os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
    return load_settings()


@pytest.fixture(scope="session")
def event_loop() -> Iterator[asyncio.AbstractEventLoop]:
    loop = asyncio.new_event_loop()
    try:
        yield loop
    finally:
        loop.close()


@pytest.fixture
def settings() -> Settings:
    return _build_test_settings()


@pytest_asyncio.fixture()
async def session_factory(
    settings: Settings,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_engine(settings.database_url)
    await create_all(engine)
    factory = create_session_factory(engine)
    try:
        yield factory
    finally:
        await engine.dispose()


@pytest_asyncio.fixture()
async def db_session(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        yield session
        await session.rollback()


@pytest.fixture
def sample_jpeg_bytes() -> bytes:
    img = Image.new("RGB", (64, 64), (240, 240, 240))
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=80)
    return out.getvalue()


@pytest.fixture
def sample_png_bytes() -> bytes:
    img = Image.new("RGBA", (32, 32), (255, 255, 255, 255))
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()
