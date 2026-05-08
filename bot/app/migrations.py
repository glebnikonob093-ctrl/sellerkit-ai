from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncEngine

from app.models import Base


async def create_all(engine: AsyncEngine) -> None:
    """Create all tables defined in app.models if they do not exist yet."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
