"""Анализ карточек конкурентов на WB / Ozon / Авито.

Парсинг — через ScraperAPI (тот же, что в `avito-reseller-bot`). AI-резюме —
через `CopywriterService`-провайдеров (Groq/Gemini), чтобы не плодить
дублирующий слой провайдеров.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import quote

import httpx
from bs4 import BeautifulSoup

from app.config import Settings
from app.modules.copywriter.providers import (
    TextProvider,
    build_text_providers,
)


@dataclass
class CompetitorCard:
    marketplace: str
    external_id: str
    url: str
    title: str | None = None
    price: int | None = None
    rating: float | None = None
    review_count: int | None = None
    description: str | None = None


SUPPORTED_MARKETS = ("wb", "ozon", "avito")


_AVITO_ID_RE = re.compile(r"_(\d{6,15})(?:[/?]|$)")
_WB_ID_RE = re.compile(r"/catalog/(\d+)/")
_OZON_ID_RE = re.compile(r"/product/[^?]*?-(\d+)/?")


def detect_marketplace(url: str) -> str | None:
    u = url.lower()
    if "wildberries.ru" in u or "wb.ru" in u:
        return "wb"
    if "ozon.ru" in u:
        return "ozon"
    if "avito.ru" in u or "avito.com" in u:
        return "avito"
    return None


def extract_external_id(url: str, marketplace: str) -> str | None:
    if marketplace == "wb":
        m = _WB_ID_RE.search(url)
        return m.group(1) if m else None
    if marketplace == "ozon":
        m = _OZON_ID_RE.search(url)
        return m.group(1) if m else None
    if marketplace == "avito":
        m = _AVITO_ID_RE.search(url)
        return m.group(1) if m else None
    return None


class CompetitorService:
    def __init__(self, settings: Settings) -> None:
        self._scraper_key = settings.scraper_api_key
        self._scraper_provider = settings.scraper_provider
        self._text_providers: list[TextProvider] = build_text_providers(settings)

    async def fetch(self, url: str) -> CompetitorCard:
        marketplace = detect_marketplace(url)
        if marketplace is None:
            raise ValueError(f"Unsupported marketplace URL: {url}")
        external_id = extract_external_id(url, marketplace) or "unknown"

        if not self._scraper_key:
            return CompetitorCard(
                marketplace=marketplace,
                external_id=external_id,
                url=url,
                title=None,
                price=None,
                description=(
                    "Парсинг не настроен: добавьте SCRAPER_API_KEY в .env, "
                    "чтобы включить чтение карточек конкурентов."
                ),
            )

        target = "https://api.scraperapi.com"
        params = {"api_key": self._scraper_key, "url": url, "render": "false"}
        async with httpx.AsyncClient(timeout=45) as client:
            resp = await client.get(target, params=params)
            resp.raise_for_status()
            html = resp.text

        if marketplace == "wb":
            return self._parse_wb(html, url=url, external_id=external_id)
        if marketplace == "ozon":
            return self._parse_ozon(html, url=url, external_id=external_id)
        return self._parse_avito(html, url=url, external_id=external_id)

    def _parse_wb(
        self, html: str, *, url: str, external_id: str
    ) -> CompetitorCard:
        # Wildberries отдаёт цены через JSON-API, но базовые поля — в HTML.
        soup = BeautifulSoup(html, "lxml")
        title_el = soup.find("h1") or soup.find("meta", {"property": "og:title"})
        title = (
            title_el.get_text(strip=True)
            if title_el and getattr(title_el, "get_text", None)
            else (title_el.get("content") if title_el else None)
        )
        price = _first_int(soup.get_text(" ", strip=True), prefer_max=False)
        return CompetitorCard(
            marketplace="wb",
            external_id=external_id,
            url=url,
            title=title,
            price=price,
        )

    def _parse_ozon(
        self, html: str, *, url: str, external_id: str
    ) -> CompetitorCard:
        soup = BeautifulSoup(html, "lxml")
        title_el = soup.find("h1") or soup.find("meta", {"property": "og:title"})
        title = (
            title_el.get_text(strip=True)
            if title_el and getattr(title_el, "get_text", None)
            else (title_el.get("content") if title_el else None)
        )
        price = _first_int(soup.get_text(" ", strip=True), prefer_max=False)
        return CompetitorCard(
            marketplace="ozon",
            external_id=external_id,
            url=url,
            title=title,
            price=price,
        )

    def _parse_avito(
        self, html: str, *, url: str, external_id: str
    ) -> CompetitorCard:
        soup = BeautifulSoup(html, "lxml")
        title_el = soup.find("h1") or soup.find("meta", {"property": "og:title"})
        title = (
            title_el.get_text(strip=True)
            if title_el and getattr(title_el, "get_text", None)
            else (title_el.get("content") if title_el else None)
        )
        price_meta = soup.find("meta", {"itemprop": "price"})
        price: int | None = None
        if price_meta and price_meta.get("content"):
            try:
                price = int(price_meta["content"])
            except ValueError:
                price = None
        if price is None:
            price = _first_int(soup.get_text(" ", strip=True))
        desc_el = soup.find("meta", {"property": "og:description"})
        description = desc_el.get("content") if desc_el else None
        return CompetitorCard(
            marketplace="avito",
            external_id=external_id,
            url=url,
            title=title,
            price=price,
            description=description,
        )

    async def summarize(self, cards: list[CompetitorCard]) -> str:
        if not cards:
            return ""
        prepared = "\n".join(
            f"- [{c.marketplace}] {c.title or '(без названия)'} — "
            f"{c.price if c.price else '?'}₽ — {c.url}"
            for c in cards
        )
        system = (
            "Ты — продуктовый аналитик для маркетплейсов. Кратко выделяй "
            "сильные/слабые места карточек и возможности отстройки."
        )
        user = (
            "Проанализируй карточки конкурентов: общая ценовая вилка, типичный "
            "ассортимент, очевидные пробелы (характеристики, описание, фото). "
            "Дай 5 конкретных рекомендаций для собственной карточки.\n\n"
            f"{prepared}"
        )
        last_err: Exception | None = None
        for provider in self._text_providers:
            try:
                res = await provider.chat(
                    system=system, user=user, max_tokens=600, temperature=0.4
                )
                return res.text
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                continue
        if last_err:
            raise last_err
        return ""


def _first_int(text: str, *, prefer_max: bool = False) -> int | None:
    nums = [int(m.replace(" ", "")) for m in re.findall(r"\d[\d\s]{2,}", text)]
    if not nums:
        return None
    return max(nums) if prefer_max else min(nums)


def build_search_url(marketplace: str, query: str) -> str:
    q = quote(query)
    if marketplace == "wb":
        return f"https://www.wildberries.ru/catalog/0/search.aspx?search={q}"
    if marketplace == "ozon":
        return f"https://www.ozon.ru/search/?text={q}"
    return f"https://www.avito.ru/all?q={q}"
