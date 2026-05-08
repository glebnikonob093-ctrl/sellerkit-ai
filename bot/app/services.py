"""Контейнер сервисов, общий для FastAPI и бота."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.billing import BillingService
from app.config import Settings
from app.modules.competitors import CompetitorService
from app.modules.copywriter import CopywriterService
from app.modules.infographic import InfographicService
from app.modules.photo import PhotoService
from app.modules.tryon import TryOnService
from app.modules.video import VideoService
from app.storage import LocalAssetStorage, make_default_storage


@dataclass
class AppServices:
    settings: Settings
    engine: AsyncEngine
    session_factory: async_sessionmaker[AsyncSession]
    billing: BillingService
    storage: LocalAssetStorage
    photo: PhotoService
    copywriter: CopywriterService
    infographic: InfographicService
    video: VideoService
    tryon: TryOnService
    competitors: CompetitorService


def build_services(
    settings: Settings,
    engine: AsyncEngine,
    session_factory: async_sessionmaker[AsyncSession],
) -> AppServices:
    storage = make_default_storage(settings.database_url)
    return AppServices(
        settings=settings,
        engine=engine,
        session_factory=session_factory,
        billing=BillingService(session_factory=session_factory, settings=settings),
        storage=storage,
        photo=PhotoService(settings),
        copywriter=CopywriterService(settings),
        infographic=InfographicService(),
        video=VideoService(settings),
        tryon=TryOnService(settings),
        competitors=CompetitorService(settings),
    )
