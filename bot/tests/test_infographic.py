"""Infographic: рендер слайдов и парсинг hex."""

from __future__ import annotations

import io

import pytest
from PIL import Image

from app.modules.infographic.service import (
    InfographicService,
    SlideInputs,
    _hex_to_rgb,
    list_templates,
)


def test_hex_to_rgb_lower_case() -> None:
    assert _hex_to_rgb("#ff5a1f") == (255, 90, 31)


def test_hex_to_rgb_upper_case_no_hash() -> None:
    assert _hex_to_rgb("FF5A1F") == (255, 90, 31)


def test_hex_to_rgb_invalid_raises() -> None:
    with pytest.raises(ValueError):
        _hex_to_rgb("#zzz")


def test_list_templates_non_empty() -> None:
    keys = {t.key for t in list_templates()}
    assert {"benefits", "badges", "howto", "comparison", "usage"} <= keys


def test_render_slide_without_background() -> None:
    svc = InfographicService()
    slide = svc.render_slide(
        background_image=None,
        inputs=SlideInputs(
            template_key="benefits",
            title="Лучший выбор",
            bullets=["Доставка по РФ", "Гарантия 1 год", "Возврат 14 дней"],
            accent_color="#FF5A1F",
        ),
        size=(540, 720),
    )
    assert slide.mime == "image/jpeg"
    img = Image.open(io.BytesIO(slide.image_bytes))
    assert img.size == (540, 720)


def test_render_slide_with_background(sample_jpeg_bytes: bytes) -> None:
    svc = InfographicService()
    slide = svc.render_slide(
        background_image=sample_jpeg_bytes,
        inputs=SlideInputs(
            template_key="benefits",
            title="Тест",
            bullets=["один", "два"],
        ),
        size=(540, 720),
    )
    img = Image.open(io.BytesIO(slide.image_bytes))
    assert img.size == (540, 720)


def test_render_pack_returns_multiple_slides() -> None:
    svc = InfographicService()
    pack = svc.render_pack(
        background_image=None,
        slides=[
            SlideInputs(template_key="benefits", title="A", bullets=["x"]),
            SlideInputs(template_key="badges", title="B", bullets=["y"]),
        ],
        size=(540, 720),
    )
    assert len(pack) == 2
