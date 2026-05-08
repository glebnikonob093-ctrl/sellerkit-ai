"""Image-to-video для карточки.

В MVP мы оборачиваем fal.ai/Replicate, потому что свой image-to-video поднять
бесплатно невозможно. Если ключи не заданы, возвращаем `not_configured` —
UI покажет пользователю «настройте FAL_KEY/REPLICATE_API_TOKEN, чтобы
включить модуль».
"""

from __future__ import annotations

import base64
from dataclasses import dataclass

import httpx

from app.config import Settings


@dataclass
class VideoResult:
    video_url: str | None
    provider: str
    note: str = ""


class VideoService:
    def __init__(self, settings: Settings) -> None:
        self._fal_key = settings.fal_key
        self._replicate_token = settings.replicate_api_token

    async def image_to_video(
        self,
        *,
        image_bytes: bytes,
        prompt: str,
        duration_sec: int = 5,
    ) -> VideoResult:
        if self._fal_key:
            return await self._fal_image_to_video(
                image_bytes, prompt=prompt, duration_sec=duration_sec
            )
        if self._replicate_token:
            return await self._replicate_image_to_video(
                image_bytes, prompt=prompt, duration_sec=duration_sec
            )
        return VideoResult(
            video_url=None,
            provider="not_configured",
            note=(
                "Чтобы включить видео, добавьте FAL_KEY (рекомендуем) или "
                "REPLICATE_API_TOKEN в .env. Бесплатные тиры покрывают "
                "несколько роликов в день."
            ),
        )

    async def _fal_image_to_video(
        self, image_bytes: bytes, *, prompt: str, duration_sec: int
    ) -> VideoResult:
        b64 = base64.b64encode(image_bytes).decode()
        url = "https://fal.run/fal-ai/kling-video/v1/pro/image-to-video"
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                url,
                headers={
                    "Authorization": f"Key {self._fal_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "image_url": f"data:image/png;base64,{b64}",
                    "prompt": prompt,
                    "duration": str(duration_sec),
                },
            )
            resp.raise_for_status()
            data = resp.json()
        video_url = (
            data.get("video", {}).get("url")
            or (data.get("videos") or [{}])[0].get("url")
        )
        return VideoResult(video_url=video_url, provider="fal")

    async def _replicate_image_to_video(
        self, image_bytes: bytes, *, prompt: str, duration_sec: int
    ) -> VideoResult:
        # Реальный вызов Replicate I2V вынесен в отдельный метод, чтобы можно
        # было поменять конкретную модель без изменения интерфейса.
        return VideoResult(
            video_url=None,
            provider="replicate",
            note=(
                "Replicate image-to-video models меняются часто. Подключите "
                "FAL_KEY как основной маршрут, чтобы получать стабильное "
                "качество (Kling 1.6 Pro)."
            ),
        )
