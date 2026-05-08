from __future__ import annotations

import os
from dataclasses import dataclass


def _get_int(name: str, default: int) -> int:
    v = os.getenv(name)
    if v is None or v == "":
        return default
    try:
        return int(v)
    except ValueError:
        return default


def _get_bool(name: str, default: bool) -> bool:
    v = (os.getenv(name, "") or "").strip().lower()
    if not v:
        return default
    return v in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    bot_token: str
    webapp_url: str
    api_host: str
    api_port: int
    database_url: str
    telegram_proxy_url: str

    # Text providers
    groq_api_key: str
    groq_text_model: str
    gemini_api_key: str
    gemini_text_model: str

    # Photo providers
    fal_key: str
    fal_bg_remove_model: str
    fal_image_gen_model: str
    replicate_api_token: str
    replicate_bg_remove_model: str
    replicate_upscale_model: str

    # Scraping
    scraper_provider: str
    scraper_api_key: str

    # Free-tier daily quotas
    free_daily_photo_ops: int
    free_daily_text_ops: int
    free_daily_infographic_ops: int
    free_daily_video_ops: int


def load_settings() -> Settings:
    bot_token = os.getenv("BOT_TOKEN", "")
    if not bot_token:
        raise RuntimeError("BOT_TOKEN is required (set it in bot/.env)")
    return Settings(
        bot_token=bot_token,
        webapp_url=os.getenv("WEBAPP_URL", ""),
        api_host=os.getenv("API_HOST", "127.0.0.1"),
        api_port=_get_int("API_PORT", 8000),
        database_url=os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./data/app.db"),
        telegram_proxy_url=os.getenv("TELEGRAM_PROXY_URL", ""),
        groq_api_key=os.getenv("GROQ_API_KEY", "").strip(),
        groq_text_model=os.getenv("GROQ_TEXT_MODEL", "llama-3.3-70b-versatile").strip(),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_text_model=os.getenv("GEMINI_TEXT_MODEL", "gemini-2.0-flash").strip(),
        fal_key=os.getenv("FAL_KEY", "").strip(),
        fal_bg_remove_model=os.getenv("FAL_BG_REMOVE_MODEL", "fal-ai/birefnet").strip(),
        fal_image_gen_model=os.getenv("FAL_IMAGE_GEN_MODEL", "fal-ai/flux/dev").strip(),
        replicate_api_token=os.getenv("REPLICATE_API_TOKEN", "").strip(),
        replicate_bg_remove_model=os.getenv("REPLICATE_BG_REMOVE_MODEL", "lucataco/remove-bg").strip(),
        replicate_upscale_model=os.getenv("REPLICATE_UPSCALE_MODEL", "mv-lab/swin2sr").strip(),
        scraper_provider=os.getenv("SCRAPER_PROVIDER", "scraperapi").strip().lower(),
        scraper_api_key=os.getenv("SCRAPER_API_KEY", "").strip(),
        free_daily_photo_ops=_get_int("FREE_DAILY_PHOTO_OPS", 5),
        free_daily_text_ops=_get_int("FREE_DAILY_TEXT_OPS", 5),
        free_daily_infographic_ops=_get_int("FREE_DAILY_INFOGRAPHIC_OPS", 1),
        free_daily_video_ops=_get_int("FREE_DAILY_VIDEO_OPS", 0),
    )
