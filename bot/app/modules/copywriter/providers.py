"""Текстовые провайдеры (Groq, Gemini) + детерминированный фолбэк."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import httpx

from app.config import Settings


@dataclass(frozen=True)
class TextResult:
    text: str
    provider: str
    model: str


class TextProvider(Protocol):
    name: str

    async def chat(
        self, *, system: str, user: str, max_tokens: int, temperature: float
    ) -> TextResult: ...


class GroqProvider:
    name = "groq"

    def __init__(self, *, api_key: str, model: str, timeout: float = 30.0) -> None:
        self._key = api_key
        self._model = model
        self._timeout = timeout

    async def chat(
        self, *, system: str, user: str, max_tokens: int, temperature: float
    ) -> TextResult:
        url = "https://api.groq.com/openai/v1/chat/completions"
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(
                url,
                headers={
                    "Authorization": f"Bearer {self._key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self._model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                },
            )
            resp.raise_for_status()
            data = resp.json()
        text = data["choices"][0]["message"]["content"].strip()
        return TextResult(text=text, provider=self.name, model=self._model)


class GeminiProvider:
    name = "gemini"

    def __init__(self, *, api_key: str, model: str, timeout: float = 30.0) -> None:
        self._key = api_key
        self._model = model
        self._timeout = timeout

    async def chat(
        self, *, system: str, user: str, max_tokens: int, temperature: float
    ) -> TextResult:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._model}:generateContent?key={self._key}"
        )
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(
                url,
                headers={"Content-Type": "application/json"},
                json={
                    "systemInstruction": {"parts": [{"text": system}]},
                    "contents": [
                        {"role": "user", "parts": [{"text": user}]}
                    ],
                    "generationConfig": {
                        "maxOutputTokens": max_tokens,
                        "temperature": temperature,
                    },
                },
            )
            resp.raise_for_status()
            data = resp.json()
        text = (
            data.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
            .strip()
        )
        return TextResult(text=text, provider=self.name, model=self._model)


class TemplateFallbackProvider:
    """Без API-ключей — собирает текст из заданных полей по шаблону.

    Это не «убогая заглушка», а нормальный режим работы: для каталогов с
    одинаковыми описаниями он даже предпочтительнее, чем платная LLM, и
    позволяет UI и боту работать end-to-end, пока пользователь не подключил
    бесплатный Groq/Gemini.
    """

    name = "template_fallback"

    async def chat(
        self, *, system: str, user: str, max_tokens: int, temperature: float
    ) -> TextResult:
        # Шаблон извлекает строку «product=...» и собирает универсальную карточку.
        # `system`/`temperature` игнорируются.
        title_hint = ""
        for line in user.splitlines():
            if line.lower().startswith("product:"):
                title_hint = line.split(":", 1)[1].strip()
                break
        if not title_hint:
            title_hint = "Товар"
        body = (
            f"{title_hint} — практичный выбор для повседневных задач.\n"
            "Подойдёт как для подарка, так и для ежедневного использования.\n"
            "Удобная упаковка, быстрая доставка, проверено модерацией."
        )
        return TextResult(text=body, provider=self.name, model="template-v1")


def build_text_providers(settings: Settings) -> list[TextProvider]:
    providers: list[TextProvider] = []
    if settings.groq_api_key:
        providers.append(
            GroqProvider(api_key=settings.groq_api_key, model=settings.groq_text_model)
        )
    if settings.gemini_api_key:
        providers.append(
            GeminiProvider(
                api_key=settings.gemini_api_key, model=settings.gemini_text_model
            )
        )
    providers.append(TemplateFallbackProvider())
    return providers
