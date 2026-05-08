"""Инфографика для карточек: текстовые плашки, бейджи, преимущества.

Стек: только Pillow. Никаких внешних API. Это даёт нулевую цену операции
и гарантированный результат — нужно только подобрать шаблон и текст.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.modules.photo.providers import PhotoResult

SYSTEM_FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/Library/Fonts/Arial.ttf",
    "C:/Windows/Fonts/arial.ttf",
]


def _load_font(size: int) -> ImageFont.ImageFont:
    for path in SYSTEM_FONTS:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


@dataclass(frozen=True)
class SlideTemplate:
    key: str
    title: str
    description: str
    accent_color: tuple[int, int, int]


SLIDE_TEMPLATES: list[SlideTemplate] = [
    SlideTemplate(
        key="benefits",
        title="Преимущества",
        description="Список из 3–5 ключевых выгод сверху на изображении.",
        accent_color=(255, 90, 31),
    ),
    SlideTemplate(
        key="badges",
        title="Бейджи",
        description="Иконки-плашки: гарантия, доставка, рассрочка.",
        accent_color=(16, 24, 40),
    ),
    SlideTemplate(
        key="howto",
        title="Как использовать",
        description="3 шага по применению товара.",
        accent_color=(16, 124, 96),
    ),
    SlideTemplate(
        key="comparison",
        title="Сравнение",
        description="«До / После» или «Мы / Они» в две колонки.",
        accent_color=(118, 32, 196),
    ),
    SlideTemplate(
        key="usage",
        title="Сценарии",
        description="Где можно использовать — лента 4 пиктограмм.",
        accent_color=(20, 82, 220),
    ),
]


def list_templates() -> list[SlideTemplate]:
    return list(SLIDE_TEMPLATES)


@dataclass
class SlideInputs:
    template_key: str
    title: str
    bullets: list[str]
    accent_color: str | None = None  # hex like #RRGGBB


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    v = value.strip().lstrip("#")
    if len(v) != 6:
        raise ValueError(f"bad hex color: {value}")
    return (int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16))


def _wrap(text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current: list[str] = []
    for word in words:
        candidate = " ".join(current + [word])
        bbox = font.getbbox(candidate)
        width = bbox[2] - bbox[0]
        if width > max_width and current:
            lines.append(" ".join(current))
            current = [word]
        else:
            current.append(word)
    if current:
        lines.append(" ".join(current))
    return lines


class InfographicService:
    def render_slide(
        self,
        *,
        background_image: bytes | None,
        inputs: SlideInputs,
        size: tuple[int, int] = (1080, 1440),
    ) -> PhotoResult:
        accent = (
            _hex_to_rgb(inputs.accent_color)
            if inputs.accent_color
            else next(
                (
                    t.accent_color
                    for t in SLIDE_TEMPLATES
                    if t.key == inputs.template_key
                ),
                (255, 90, 31),
            )
        )

        if background_image:
            bg = Image.open(io.BytesIO(background_image)).convert("RGB").resize(
                size, Image.LANCZOS
            )
        else:
            bg = Image.new("RGB", size, (250, 250, 252))

        canvas = bg.copy()
        draw = ImageDraw.Draw(canvas, "RGBA")

        # Top accent stripe
        stripe_h = max(8, size[1] // 90)
        draw.rectangle((0, 0, size[0], stripe_h), fill=accent + (255,))

        # Title block
        margin = max(32, size[0] // 30)
        title_font = _load_font(max(36, size[0] // 16))
        bullet_font = _load_font(max(26, size[0] // 24))
        title_lines = _wrap(inputs.title, title_font, size[0] - 2 * margin)

        y = margin + stripe_h + margin // 2
        # Backplate for the title to keep it readable on busy photos.
        title_h = sum(
            (title_font.getbbox(line)[3] - title_font.getbbox(line)[1]) + 8
            for line in title_lines
        )
        draw.rectangle(
            (margin - 16, y - 16, size[0] - margin + 16, y + title_h + 16),
            fill=(255, 255, 255, 220),
        )
        for line in title_lines:
            draw.text((margin, y), line, fill=(16, 24, 40), font=title_font)
            bbox = title_font.getbbox(line)
            y += (bbox[3] - bbox[1]) + 8

        # Bullets — поднос внизу слайда.
        bullet_top = int(size[1] * 0.55)
        plate_h = size[1] - bullet_top - margin
        draw.rectangle(
            (margin // 2, bullet_top, size[0] - margin // 2, bullet_top + plate_h),
            fill=(16, 24, 40, 200),
        )
        by = bullet_top + margin // 2
        for bullet in inputs.bullets[:6]:
            text = f"•  {bullet}"
            bullet_lines = _wrap(text, bullet_font, size[0] - 2 * margin)
            for line in bullet_lines:
                draw.text(
                    (margin, by), line, fill=(255, 255, 255), font=bullet_font
                )
                bbox = bullet_font.getbbox(line)
                by += (bbox[3] - bbox[1]) + 6
            by += 10

        out = io.BytesIO()
        canvas.save(out, format="JPEG", quality=92)
        return PhotoResult(
            image_bytes=out.getvalue(),
            mime="image/jpeg",
            width=size[0],
            height=size[1],
            provider="pillow_infographic",
        )

    def render_pack(
        self,
        *,
        background_image: bytes | None,
        slides: list[SlideInputs],
        size: tuple[int, int] = (1080, 1440),
    ) -> list[PhotoResult]:
        return [
            self.render_slide(
                background_image=background_image, inputs=s, size=size
            )
            for s in slides
        ]
