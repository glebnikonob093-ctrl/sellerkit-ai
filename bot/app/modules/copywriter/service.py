"""AI-копирайтер: SEO-заголовок, описание, ключи, характеристики."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from app.config import Settings
from app.modules.copywriter.providers import (
    TextProvider,
    TextResult,
    build_text_providers,
)

# ---------------------------------------------------------------------------
# Промпты вынесены наверх, чтобы их можно было переопределить из тестов.
# ---------------------------------------------------------------------------
SYSTEM_BASE = (
    "Ты — опытный SEO-копирайтер для российских маркетплейсов "
    "(Wildberries, Ozon, Авито, Яндекс.Маркет, Kaspi). Пиши на русском, "
    "коротко, без воды, без эмодзи в начале строки, по делу. Учитывай "
    "правила маркетплейсов: не используй контактные данные, ссылки, "
    "восклицательные знаки в заголовках, оскорбления конкурентов."
)


@dataclass
class CardInputs:
    product: str
    category: str | None = None
    brand: str | None = None
    marketplace: str = "wb"
    audience: str | None = None
    features: list[str] | None = None
    keywords_seed: list[str] | None = None
    tone: str = "neutral"


@dataclass
class CardResult:
    title: str
    description: str
    keywords: list[str]
    characteristics: dict[str, str]
    provider: str
    model: str


class CopywriterService:
    def __init__(self, settings: Settings) -> None:
        self._providers = build_text_providers(settings)

    @property
    def providers(self) -> list[TextProvider]:
        return list(self._providers)

    async def _chat(
        self,
        *,
        system: str,
        user: str,
        max_tokens: int = 600,
        temperature: float = 0.5,
    ) -> TextResult:
        last_err: Exception | None = None
        for provider in self._providers:
            try:
                return await provider.chat(
                    system=system,
                    user=user,
                    max_tokens=max_tokens,
                    temperature=temperature,
                )
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                continue
        if last_err is not None:
            raise last_err
        raise RuntimeError("no text providers configured")

    @staticmethod
    def _format_inputs(inputs: CardInputs) -> str:
        lines = [
            f"product: {inputs.product}",
            f"marketplace: {inputs.marketplace}",
        ]
        if inputs.category:
            lines.append(f"category: {inputs.category}")
        if inputs.brand:
            lines.append(f"brand: {inputs.brand}")
        if inputs.audience:
            lines.append(f"audience: {inputs.audience}")
        if inputs.features:
            lines.append("features: " + "; ".join(inputs.features))
        if inputs.keywords_seed:
            lines.append("keywords_seed: " + ", ".join(inputs.keywords_seed))
        lines.append(f"tone: {inputs.tone}")
        return "\n".join(lines)

    async def title(self, inputs: CardInputs) -> TextResult:
        user = (
            "Сгенерируй один SEO-заголовок до 100 символов для маркетплейса. "
            "Структура: тип товара + ключевая характеристика + бренд (если есть). "
            "Без эмодзи, без избытка прилагательных. Выведи только сам заголовок одной строкой.\n\n"
            + self._format_inputs(inputs)
        )
        return await self._chat(system=SYSTEM_BASE, user=user, max_tokens=80, temperature=0.4)

    async def description(self, inputs: CardInputs) -> TextResult:
        user = (
            "Напиши описание карточки товара 800–1200 знаков с пробелами. "
            "Структура: 1) краткое описание (2 предложения), 2) преимущества "
            "списком (5 пунктов), 3) сценарии использования (2–3 фразы), "
            "4) что в комплекте, если уместно. Без эмодзи, без оценочных "
            "восклицаний типа 'идеальный', 'лучший'. Выведи только текст описания.\n\n"
            + self._format_inputs(inputs)
        )
        return await self._chat(system=SYSTEM_BASE, user=user, max_tokens=900, temperature=0.5)

    async def keywords(self, inputs: CardInputs) -> TextResult:
        user = (
            "Дай 20 SEO-ключей через запятую: 10 высокочастотных + 10 длинного хвоста. "
            "Без хэштегов, без знаков препинания внутри ключа. Выведи только список, без префиксов.\n\n"
            + self._format_inputs(inputs)
        )
        return await self._chat(
            system=SYSTEM_BASE, user=user, max_tokens=300, temperature=0.4
        )

    async def characteristics(self, inputs: CardInputs) -> TextResult:
        user = (
            "Сгенерируй характеристики карточки в формате JSON-объекта "
            "(ключ — название, значение — строковое значение). 8–12 пунктов. "
            "Выведи ТОЛЬКО валидный JSON без обёртки markdown.\n\n"
            + self._format_inputs(inputs)
        )
        return await self._chat(
            system=SYSTEM_BASE, user=user, max_tokens=500, temperature=0.3
        )

    async def full_card(self, inputs: CardInputs) -> CardResult:
        title_res = await self.title(inputs)
        description_res = await self.description(inputs)
        keywords_res = await self.keywords(inputs)
        chars_res = await self.characteristics(inputs)
        return CardResult(
            title=title_res.text.strip().splitlines()[0] if title_res.text else "",
            description=description_res.text.strip(),
            keywords=parse_keyword_list(keywords_res.text),
            characteristics=parse_json_chars(chars_res.text),
            provider=title_res.provider,
            model=title_res.model,
        )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def parse_keyword_list(raw: str) -> list[str]:
    if not raw:
        return []
    cleaned = raw.replace("\n", ",").replace(";", ",")
    parts = [p.strip().strip("•-—*0123456789. ") for p in cleaned.split(",")]
    return [p for p in parts if p]


def parse_json_chars(raw: str) -> dict[str, str]:
    if not raw:
        return {}
    raw = raw.strip()
    # Strip ```json fences if the model emitted them despite instructions.
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?", "", raw, count=1).rstrip("`").strip()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k): str(v) for k, v in data.items()}
