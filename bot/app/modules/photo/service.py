"""Photo service: высокоуровневые операции с фото товара."""

from __future__ import annotations

from dataclasses import dataclass

from app.config import Settings
from app.modules.photo.providers import (
    PhotoProvider,
    PhotoResult,
    add_watermark,
    build_photo_providers,
    fit_to_marketplace,
)


@dataclass
class StudioBackground:
    key: str
    title: str
    prompt: str


STUDIO_PRESETS: list[StudioBackground] = [
    StudioBackground(
        key="white",
        title="Чистый белый",
        prompt="clean studio background, soft lighting, professional product photo, no shadows, white seamless backdrop",
    ),
    StudioBackground(
        key="gradient_warm",
        title="Тёплый градиент",
        prompt="soft warm beige to peach gradient studio background, professional product photo, soft lighting, premium look",
    ),
    StudioBackground(
        key="gradient_cool",
        title="Холодный градиент",
        prompt="soft cool grey to light blue gradient studio background, professional product photo, soft lighting, premium look",
    ),
    StudioBackground(
        key="texture_concrete",
        title="Бетон / минимализм",
        prompt="minimalist concrete texture background, top-down studio lighting, modern editorial product photography",
    ),
    StudioBackground(
        key="lifestyle_kitchen",
        title="Лайфстайл: кухня",
        prompt="modern kitchen interior in soft natural light, blurred background, lifestyle product photography, scandinavian style",
    ),
    StudioBackground(
        key="lifestyle_office",
        title="Лайфстайл: офис",
        prompt="bright modern home office desk, blurred background, lifestyle product shot, soft daylight, clean composition",
    ),
]


def list_studio_presets() -> list[StudioBackground]:
    return list(STUDIO_PRESETS)


class PhotoService:
    """Все фото-операции бота. Ничего не знает про DB — только про провайдеров.

    Любая операция возвращает `PhotoResult`, который выше по стеку
    (api/handlers) сохраняется в Asset и отправляется пользователю.
    """

    def __init__(self, settings: Settings) -> None:
        self._providers = build_photo_providers(settings)

    @property
    def providers(self) -> list[PhotoProvider]:
        return list(self._providers)

    async def _run_with_fallback(
        self, fn_name: str, *args, **kwargs
    ) -> PhotoResult:
        last_err: Exception | None = None
        for provider in self._providers:
            fn = getattr(provider, fn_name)
            try:
                return await fn(*args, **kwargs)
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                continue
        if last_err is not None:
            raise last_err
        raise RuntimeError("no photo providers configured")

    async def remove_background(self, image_bytes: bytes) -> PhotoResult:
        return await self._run_with_fallback("remove_background", image_bytes)

    async def replace_background(
        self, image_bytes: bytes, *, preset_key: str
    ) -> PhotoResult:
        preset = next((p for p in STUDIO_PRESETS if p.key == preset_key), None)
        if preset is None:
            preset = STUDIO_PRESETS[0]
        return await self._run_with_fallback(
            "replace_background", image_bytes, prompt=preset.prompt
        )

    async def upscale(self, image_bytes: bytes, *, scale: int = 2) -> PhotoResult:
        if scale not in (2, 4):
            scale = 2
        return await self._run_with_fallback("upscale", image_bytes, scale=scale)

    def fit_marketplace(
        self, image_bytes: bytes, *, marketplace: str
    ) -> PhotoResult:
        return fit_to_marketplace(image_bytes, marketplace)

    def watermark(self, image_bytes: bytes, *, text: str) -> PhotoResult:
        return add_watermark(image_bytes, text)

    async def batch_pack(
        self,
        image_bytes: bytes,
        *,
        preset_key: str,
        marketplace: str,
        scale: int = 2,
    ) -> PhotoResult:
        """Удаление фона → студийная замена → апскейл → подгон под маркет."""
        replaced = await self.replace_background(image_bytes, preset_key=preset_key)
        upscaled = await self.upscale(replaced.image_bytes, scale=scale)
        fitted = self.fit_marketplace(upscaled.image_bytes, marketplace=marketplace)
        return fitted
