"""Каталог цен модулей в Telegram Stars + лимитов freemium.

Каждая операция в системе должна быть задокументирована здесь. Это единственная
точка истины для биллинга и тарифов: и бот, и Mini App, и тесты используют этот
каталог.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PriceItem:
    module: str
    action: str
    title: str
    stars_cost: int
    description: str = ""


# Модуль → action → PriceItem
PRICE_CATALOG: dict[str, PriceItem] = {
    # --- Photo studio ---
    "photo.bg_remove": PriceItem(
        module="photo",
        action="bg_remove",
        title="Удалить фон",
        stars_cost=5,
        description="Точное вырезание объекта (BiRefNet/RMBG)",
    ),
    "photo.studio_replace": PriceItem(
        module="photo",
        action="studio_replace",
        title="Студийный фон",
        stars_cost=10,
        description="Замена фона на белый/градиент/текстуру",
    ),
    "photo.lifestyle": PriceItem(
        module="photo",
        action="lifestyle",
        title="Лайфстайл-сцена",
        stars_cost=15,
        description="Подстановка товара в реалистичную сцену",
    ),
    "photo.upscale": PriceItem(
        module="photo",
        action="upscale",
        title="Апскейл x2/x4",
        stars_cost=8,
        description="Повышение разрешения для маркетплейса",
    ),
    "photo.fit_marketplace": PriceItem(
        module="photo",
        action="fit_marketplace",
        title="Подгон под маркетплейс",
        stars_cost=2,
        description="Обрезка под WB/Ozon/Авито пропорции",
    ),
    "photo.batch_pack": PriceItem(
        module="photo",
        action="batch_pack",
        title="Пакет: фон+студия+апскейл",
        stars_cost=20,
        description="Полная подготовка в один клик",
    ),
    # --- Copywriter ---
    "copywriter.title": PriceItem(
        module="copywriter",
        action="title",
        title="SEO-заголовок",
        stars_cost=2,
    ),
    "copywriter.description": PriceItem(
        module="copywriter",
        action="description",
        title="SEO-описание",
        stars_cost=3,
    ),
    "copywriter.keywords": PriceItem(
        module="copywriter",
        action="keywords",
        title="Ключевые слова",
        stars_cost=2,
    ),
    "copywriter.characteristics": PriceItem(
        module="copywriter",
        action="characteristics",
        title="Характеристики (структура)",
        stars_cost=3,
    ),
    "copywriter.full_card": PriceItem(
        module="copywriter",
        action="full_card",
        title="Полный текст карточки",
        stars_cost=8,
        description="Заголовок + описание + ключи + характеристики",
    ),
    # --- Infographic ---
    "infographic.slide": PriceItem(
        module="infographic",
        action="slide",
        title="Один слайд",
        stars_cost=4,
    ),
    "infographic.pack5": PriceItem(
        module="infographic",
        action="pack5",
        title="Пакет 5 слайдов",
        stars_cost=15,
    ),
    # --- Video ---
    "video.story": PriceItem(
        module="video",
        action="story",
        title="Видео-карточка 5 сек",
        stars_cost=40,
        description="Image-to-video для Reels/маркетплейса",
    ),
    # --- Try-on ---
    "tryon.single": PriceItem(
        module="tryon",
        action="single",
        title="Виртуальная примерка",
        stars_cost=15,
        description="IDM-VTON: одежда на модели",
    ),
    # --- Competitors ---
    "competitors.snapshot": PriceItem(
        module="competitors",
        action="snapshot",
        title="Снимок карточки",
        stars_cost=3,
        description="Парсинг WB/Ozon/Авито",
    ),
    "competitors.summary": PriceItem(
        module="competitors",
        action="summary",
        title="AI-резюме конкурентов",
        stars_cost=10,
        description="3–10 карточек → выводы и слабые места",
    ),
}


# Subscription tiers
SUBSCRIPTION_TIERS = {
    "free": {
        "title": "Free",
        "stars_cost": 0,
        "monthly_stars_grant": 0,
        "perks": [
            "5 фото-операций в день",
            "5 копирайт-операций в день",
            "1 инфографика в день",
        ],
    },
    "lite": {
        "title": "LITE",
        "stars_cost": 299,
        "monthly_stars_grant": 350,
        "perks": [
            "Лимит фото — 50 в день",
            "Безлимит на текст",
            "5 видео-карточек/мес",
            "Сохранение брендкита",
        ],
    },
    "pro": {
        "title": "PRO",
        "stars_cost": 999,
        "monthly_stars_grant": 1200,
        "perks": [
            "Безлимит на фото и текст",
            "20 видео-карточек/мес",
            "Виртуальная примерка",
            "Анализ конкурентов",
            "Очередь батчей",
        ],
    },
    "business": {
        "title": "BUSINESS",
        "stars_cost": 2990,
        "monthly_stars_grant": 4000,
        "perks": [
            "Команда до 5 человек",
            "Все модули без ограничений",
            "Avito → WB реселл-связка",
            "Приоритетная очередь",
            "API-доступ",
        ],
    },
}


def get_price(action_key: str) -> PriceItem:
    item = PRICE_CATALOG.get(action_key)
    if item is None:
        raise KeyError(f"Unknown action_key: {action_key}")
    return item


def list_module_prices(module: str) -> list[PriceItem]:
    return [p for p in PRICE_CATALOG.values() if p.module == module]
