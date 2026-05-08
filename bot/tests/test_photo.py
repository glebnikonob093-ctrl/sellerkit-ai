"""Photo: убеждаемся, что fallback на Pillow всегда работает без API-ключей."""

from __future__ import annotations

import io

import pytest
from PIL import Image

from app.modules.photo.providers import (
    PillowFallbackProvider,
    add_watermark,
    fit_to_marketplace,
)


@pytest.mark.asyncio
async def test_pillow_remove_background_returns_png(sample_jpeg_bytes: bytes) -> None:
    provider = PillowFallbackProvider()
    result = await provider.remove_background(sample_jpeg_bytes)
    assert result.mime == "image/png"
    img = Image.open(io.BytesIO(result.image_bytes))
    assert img.format == "PNG"
    assert img.size == (64, 64)


@pytest.mark.asyncio
async def test_pillow_replace_background_outputs_jpeg(
    sample_jpeg_bytes: bytes,
) -> None:
    provider = PillowFallbackProvider()
    result = await provider.replace_background(
        sample_jpeg_bytes, prompt="white studio"
    )
    assert result.mime == "image/jpeg"
    img = Image.open(io.BytesIO(result.image_bytes))
    assert img.format == "JPEG"


@pytest.mark.asyncio
async def test_pillow_upscale_doubles_size(sample_jpeg_bytes: bytes) -> None:
    provider = PillowFallbackProvider()
    result = await provider.upscale(sample_jpeg_bytes, scale=2)
    img = Image.open(io.BytesIO(result.image_bytes))
    assert img.size == (128, 128)


def test_fit_to_marketplace_wb_uses_3x4(sample_jpeg_bytes: bytes) -> None:
    result = fit_to_marketplace(sample_jpeg_bytes, "wb")
    assert (result.width, result.height) == (1080, 1440)


def test_fit_to_marketplace_unknown_raises(sample_jpeg_bytes: bytes) -> None:
    with pytest.raises(KeyError):
        fit_to_marketplace(sample_jpeg_bytes, "etsy")


def test_add_watermark_keeps_dimensions(sample_jpeg_bytes: bytes) -> None:
    result = add_watermark(sample_jpeg_bytes, "SellerKit AI")
    assert (result.width, result.height) == (64, 64)
    assert result.mime == "image/jpeg"
