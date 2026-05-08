"""Виртуальная примерка одежды (IDM-VTON / catvton).

Использует fal.ai как основной провайдер (стабильнее чем self-host SDXL-LoRA).
"""

from __future__ import annotations

import base64
from dataclasses import dataclass

import httpx

from app.config import Settings


@dataclass
class TryOnResult:
    image_url: str | None
    provider: str
    note: str = ""


class TryOnService:
    def __init__(self, settings: Settings) -> None:
        self._fal_key = settings.fal_key

    async def try_on(
        self,
        *,
        person_bytes: bytes,
        garment_bytes: bytes,
        garment_type: str = "tops",
    ) -> TryOnResult:
        if not self._fal_key:
            return TryOnResult(
                image_url=None,
                provider="not_configured",
                note=(
                    "Виртуальная примерка работает через fal.ai (модель "
                    "fal-ai/idm-vton). Добавьте FAL_KEY в .env, чтобы "
                    "включить модуль."
                ),
            )
        person_b64 = base64.b64encode(person_bytes).decode()
        garment_b64 = base64.b64encode(garment_bytes).decode()
        url = "https://fal.run/fal-ai/idm-vton"
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                url,
                headers={
                    "Authorization": f"Key {self._fal_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "human_image_url": f"data:image/png;base64,{person_b64}",
                    "garment_image_url": f"data:image/png;base64,{garment_b64}",
                    "category": garment_type,
                },
            )
            resp.raise_for_status()
            data = resp.json()
        image_url = (
            data.get("image", {}).get("url")
            or (data.get("images") or [{}])[0].get("url")
        )
        return TryOnResult(image_url=image_url, provider="fal")
