"""Каталог цен: проверяем целостность и helper'ы."""

from __future__ import annotations

import pytest

from app.pricing import (
    PRICE_CATALOG,
    SUBSCRIPTION_TIERS,
    get_price,
    list_module_prices,
)


def test_price_catalog_keys_match_module_action() -> None:
    """Ключ каталога должен иметь форму '<module>.<action>' и совпадать с полями."""
    for key, item in PRICE_CATALOG.items():
        assert key == f"{item.module}.{item.action}", key
        assert item.stars_cost >= 0
        assert item.title


def test_get_price_known_action() -> None:
    item = get_price("photo.bg_remove")
    assert item.module == "photo"
    assert item.action == "bg_remove"
    assert item.stars_cost > 0


def test_get_price_unknown_raises() -> None:
    with pytest.raises(KeyError):
        get_price("photo.nope")


def test_list_module_prices_filters_correctly() -> None:
    photo = list_module_prices("photo")
    assert photo, "photo module should have priced actions"
    assert all(p.module == "photo" for p in photo)


def test_subscription_tiers_have_required_fields() -> None:
    expected = {"title", "stars_cost", "monthly_stars_grant", "perks"}
    for slug, tier in SUBSCRIPTION_TIERS.items():
        assert expected.issubset(tier.keys()), slug
        assert isinstance(tier["perks"], list)
        assert tier["perks"], slug


def test_free_tier_is_free() -> None:
    assert SUBSCRIPTION_TIERS["free"]["stars_cost"] == 0
