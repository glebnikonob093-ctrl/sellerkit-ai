"""Абстракция над провайдерами фото-обработки.

Идея: модуль `service.py` не должен знать, что под капотом — fal.ai, Replicate
или локальный Pillow. Каждый провайдер реализует интерфейс `PhotoProvider`,
а `PhotoService` выбирает первый доступный (с ключом из настроек) и при сбое
переходит к следующему.

Все методы возвращают `PhotoResult` — байты результата + meta-информацию,
которую `PhotoService` сохраняет в Asset.
"""

from __future__ import annotations

import base64
import io
from dataclasses import dataclass
from typing import Protocol

import httpx
from PIL import Image, ImageDraw, ImageFilter

from app.config import Settings


@dataclass(frozen=True)
class PhotoResult:
    image_bytes: bytes
    mime: str
    width: int
    height: int
    provider: str


class PhotoProvider(Protocol):
    name: str

    async def remove_background(self, image_bytes: bytes) -> PhotoResult: ...
    async def replace_background(
        self, image_bytes: bytes, *, prompt: str
    ) -> PhotoResult: ...
    async def upscale(self, image_bytes: bytes, *, scale: int) -> PhotoResult: ...


# ---------------------------------------------------------------------------
# Fallback provider: pure Pillow. Always available, never calls external APIs.
# Quality is intentionally modest — its job is to keep the product runnable
# without API keys (so contributors can develop the UI and bot without paying
# for tokens) and to return *something* deterministic in tests.
# ---------------------------------------------------------------------------
class PillowFallbackProvider:
    name = "pillow_fallback"

    async def remove_background(self, image_bytes: bytes) -> PhotoResult:
        img = Image.open(io.BytesIO(image_bytes)).convert("RGBA")
        # Trivial chroma-style trick: take corner pixel as bg colour and
        # alpha-out everything within Manhattan threshold. Good enough for
        # solid-colour catalog photos that the photo MVP often gets.
        bg = img.getpixel((0, 0))
        if not isinstance(bg, tuple):
            bg = (bg, bg, bg, 255)
        threshold = 30
        pixels = img.load()
        if pixels is not None:
            for y in range(img.height):
                for x in range(img.width):
                    px = pixels[x, y]
                    if isinstance(px, tuple) and len(px) >= 3:
                        if (
                            abs(px[0] - bg[0]) < threshold
                            and abs(px[1] - bg[1]) < threshold
                            and abs(px[2] - bg[2]) < threshold
                        ):
                            pixels[x, y] = (px[0], px[1], px[2], 0)
        out = io.BytesIO()
        img.save(out, format="PNG")
        return PhotoResult(
            image_bytes=out.getvalue(),
            mime="image/png",
            width=img.width,
            height=img.height,
            provider=self.name,
        )

    async def replace_background(
        self, image_bytes: bytes, *, prompt: str
    ) -> PhotoResult:
        # Cut subject with the same trick, then paste onto a soft white→grey
        # gradient — это «студия» для бесплатного режима.
        cutout = await self.remove_background(image_bytes)
        subject = Image.open(io.BytesIO(cutout.image_bytes)).convert("RGBA")
        bg = Image.new("RGB", subject.size, (255, 255, 255))
        gradient = Image.new("L", subject.size)
        for y in range(subject.size[1]):
            shade = 255 - int(40 * y / max(subject.size[1] - 1, 1))
            for x in range(subject.size[0]):
                gradient.putpixel((x, y), shade)
        bg = Image.merge("RGB", (gradient, gradient, gradient))
        bg = bg.filter(ImageFilter.GaussianBlur(2))
        bg.paste(subject, (0, 0), subject)
        out = io.BytesIO()
        bg.save(out, format="JPEG", quality=92)
        return PhotoResult(
            image_bytes=out.getvalue(),
            mime="image/jpeg",
            width=bg.width,
            height=bg.height,
            provider=self.name,
        )

    async def upscale(self, image_bytes: bytes, *, scale: int) -> PhotoResult:
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        new_size = (img.width * scale, img.height * scale)
        up = img.resize(new_size, Image.LANCZOS)
        out = io.BytesIO()
        up.save(out, format="JPEG", quality=92)
        return PhotoResult(
            image_bytes=out.getvalue(),
            mime="image/jpeg",
            width=up.width,
            height=up.height,
            provider=self.name,
        )


# ---------------------------------------------------------------------------
# fal.ai provider — only enabled when FAL_KEY is set. Uses the public REST
# endpoint so we don't pull the official SDK (saves 30 MB and one transitive
# dependency tree). Fails gracefully so PhotoService can fall back.
# ---------------------------------------------------------------------------
class FalProvider:
    name = "fal"

    def __init__(
        self,
        *,
        api_key: str,
        bg_remove_model: str,
        image_gen_model: str,
        timeout: float = 60.0,
    ) -> None:
        self._key = api_key
        self._bg_remove_model = bg_remove_model
        self._image_gen_model = image_gen_model
        self._timeout = timeout

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Key {self._key}",
            "Content-Type": "application/json",
        }

    async def _post_sync(self, model: str, payload: dict) -> dict:
        url = f"https://fal.run/{model}"
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(url, headers=self._headers(), json=payload)
            resp.raise_for_status()
            return resp.json()

    async def _data_url(self, image_bytes: bytes) -> str:
        b64 = base64.b64encode(image_bytes).decode()
        return f"data:image/png;base64,{b64}"

    async def _download(self, url: str) -> bytes:
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.content

    async def remove_background(self, image_bytes: bytes) -> PhotoResult:
        out = await self._post_sync(
            self._bg_remove_model, {"image_url": await self._data_url(image_bytes)}
        )
        # fal.ai returns either {"image": {"url": ...}} or {"images": [{"url": ...}]}
        image_url = (
            out.get("image", {}).get("url")
            or (out.get("images") or [{}])[0].get("url")
        )
        if not image_url:
            raise RuntimeError("fal.ai response missing image url")
        data = await self._download(image_url)
        img = Image.open(io.BytesIO(data))
        return PhotoResult(
            image_bytes=data,
            mime="image/png",
            width=img.width,
            height=img.height,
            provider=self.name,
        )

    async def replace_background(
        self, image_bytes: bytes, *, prompt: str
    ) -> PhotoResult:
        # Strategy: use FLUX img2img-like endpoint if available.
        # We pass the cutout as the input image and let prompt drive the bg.
        cutout = await self.remove_background(image_bytes)
        out = await self._post_sync(
            self._image_gen_model,
            {
                "prompt": prompt,
                "image_url": await self._data_url(cutout.image_bytes),
                "image_size": "square_hd",
                "num_inference_steps": 25,
            },
        )
        image_url = (
            out.get("image", {}).get("url")
            or (out.get("images") or [{}])[0].get("url")
        )
        if not image_url:
            raise RuntimeError("fal.ai img2img response missing url")
        data = await self._download(image_url)
        img = Image.open(io.BytesIO(data))
        return PhotoResult(
            image_bytes=data,
            mime="image/jpeg" if img.format == "JPEG" else "image/png",
            width=img.width,
            height=img.height,
            provider=self.name,
        )

    async def upscale(self, image_bytes: bytes, *, scale: int) -> PhotoResult:
        out = await self._post_sync(
            "fal-ai/clarity-upscaler",
            {
                "image_url": await self._data_url(image_bytes),
                "scale": scale,
            },
        )
        image_url = (
            out.get("image", {}).get("url")
            or (out.get("images") or [{}])[0].get("url")
        )
        if not image_url:
            raise RuntimeError("fal.ai upscaler response missing url")
        data = await self._download(image_url)
        img = Image.open(io.BytesIO(data))
        return PhotoResult(
            image_bytes=data,
            mime="image/png",
            width=img.width,
            height=img.height,
            provider=self.name,
        )


# ---------------------------------------------------------------------------
# Replicate provider — same shape, different upstream.
# ---------------------------------------------------------------------------
class ReplicateProvider:
    name = "replicate"

    def __init__(
        self,
        *,
        api_token: str,
        bg_remove_model: str,
        upscale_model: str,
        timeout: float = 90.0,
    ) -> None:
        self._token = api_token
        self._bg_remove_model = bg_remove_model
        self._upscale_model = upscale_model
        self._timeout = timeout

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Token {self._token}",
            "Content-Type": "application/json",
        }

    async def _run(self, model: str, payload: dict) -> str:
        # Replicate "predictions" workflow. We poll until succeeded/failed.
        url = "https://api.replicate.com/v1/predictions"
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            create = await client.post(
                url,
                headers=self._headers(),
                json={"version": model, "input": payload},
            )
            create.raise_for_status()
            data = create.json()
            poll_url = data["urls"]["get"]
            for _ in range(60):
                resp = await client.get(poll_url, headers=self._headers())
                resp.raise_for_status()
                data = resp.json()
                if data.get("status") == "succeeded":
                    output = data.get("output")
                    if isinstance(output, list) and output:
                        return output[0]
                    if isinstance(output, str):
                        return output
                    raise RuntimeError("replicate succeeded with empty output")
                if data.get("status") in {"failed", "canceled"}:
                    raise RuntimeError(
                        f"replicate prediction failed: {data.get('error')}"
                    )
        raise TimeoutError("replicate prediction timed out")

    async def _data_url(self, image_bytes: bytes) -> str:
        b64 = base64.b64encode(image_bytes).decode()
        return f"data:image/png;base64,{b64}"

    async def _download(self, url: str) -> bytes:
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.content

    async def remove_background(self, image_bytes: bytes) -> PhotoResult:
        url = await self._run(
            self._bg_remove_model, {"image": await self._data_url(image_bytes)}
        )
        data = await self._download(url)
        img = Image.open(io.BytesIO(data))
        return PhotoResult(
            image_bytes=data,
            mime="image/png",
            width=img.width,
            height=img.height,
            provider=self.name,
        )

    async def replace_background(
        self, image_bytes: bytes, *, prompt: str
    ) -> PhotoResult:
        # Replicate doesn't have one canonical img2img endpoint. We compose:
        # 1) remove bg via existing model
        # 2) paste onto a flat colour as the simplest "studio" fallback
        # The fal-ai path is a better quality alternative.
        cutout = await self.remove_background(image_bytes)
        subject = Image.open(io.BytesIO(cutout.image_bytes)).convert("RGBA")
        bg = Image.new("RGB", subject.size, (244, 244, 247))
        bg.paste(subject, (0, 0), subject)
        out = io.BytesIO()
        bg.save(out, format="JPEG", quality=92)
        return PhotoResult(
            image_bytes=out.getvalue(),
            mime="image/jpeg",
            width=bg.width,
            height=bg.height,
            provider=self.name,
        )

    async def upscale(self, image_bytes: bytes, *, scale: int) -> PhotoResult:
        url = await self._run(
            self._upscale_model,
            {"image": await self._data_url(image_bytes), "scale": scale},
        )
        data = await self._download(url)
        img = Image.open(io.BytesIO(data))
        return PhotoResult(
            image_bytes=data,
            mime="image/png",
            width=img.width,
            height=img.height,
            provider=self.name,
        )


def build_photo_providers(settings: Settings) -> list[PhotoProvider]:
    providers: list[PhotoProvider] = []
    if settings.fal_key:
        providers.append(
            FalProvider(
                api_key=settings.fal_key,
                bg_remove_model=settings.fal_bg_remove_model,
                image_gen_model=settings.fal_image_gen_model,
            )
        )
    if settings.replicate_api_token:
        providers.append(
            ReplicateProvider(
                api_token=settings.replicate_api_token,
                bg_remove_model=settings.replicate_bg_remove_model,
                upscale_model=settings.replicate_upscale_model,
            )
        )
    providers.append(PillowFallbackProvider())
    return providers


# Утилиты, которые удобно держать вместе с провайдерами.

MARKETPLACE_RATIOS: dict[str, tuple[int, int]] = {
    "wb": (1080, 1440),  # 3:4
    "ozon": (1080, 1440),
    "avito": (1080, 1080),
    "yandex": (1080, 1080),
    "kaspi": (1024, 1024),
}


def fit_to_marketplace(image_bytes: bytes, marketplace: str) -> PhotoResult:
    """Кадрирование/паддинг под пропорции маркетплейса. Локальная Pillow-операция."""
    target = MARKETPLACE_RATIOS.get(marketplace)
    if target is None:
        raise KeyError(f"Unknown marketplace: {marketplace}")
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    tw, th = target
    src_ratio = img.width / img.height
    tgt_ratio = tw / th
    canvas = Image.new("RGB", target, (255, 255, 255))
    if abs(src_ratio - tgt_ratio) < 0.01:
        canvas = img.resize(target, Image.LANCZOS)
    elif src_ratio > tgt_ratio:
        # Картинка шире: вписываем по ширине, центруем по высоте.
        new_w = tw
        new_h = int(tw / src_ratio)
        resized = img.resize((new_w, new_h), Image.LANCZOS)
        canvas.paste(resized, (0, (th - new_h) // 2))
    else:
        new_h = th
        new_w = int(th * src_ratio)
        resized = img.resize((new_w, new_h), Image.LANCZOS)
        canvas.paste(resized, ((tw - new_w) // 2, 0))
    out = io.BytesIO()
    canvas.save(out, format="JPEG", quality=92)
    return PhotoResult(
        image_bytes=out.getvalue(),
        mime="image/jpeg",
        width=tw,
        height=th,
        provider="pillow_fit",
    )


def add_watermark(image_bytes: bytes, text: str) -> PhotoResult:
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    margin = max(8, img.width // 60)
    draw.text((margin, img.height - 2 * margin), text, fill=(255, 255, 255, 200))
    composite = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    out = io.BytesIO()
    composite.save(out, format="JPEG", quality=92)
    return PhotoResult(
        image_bytes=out.getvalue(),
        mime="image/jpeg",
        width=composite.width,
        height=composite.height,
        provider="pillow_watermark",
    )
