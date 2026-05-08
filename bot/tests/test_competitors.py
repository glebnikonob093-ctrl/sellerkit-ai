"""Competitors: detect_marketplace + extract_external_id."""

from __future__ import annotations

from app.modules.competitors.service import (
    detect_marketplace,
    extract_external_id,
)


def test_detect_marketplace_wb() -> None:
    assert detect_marketplace(
        "https://www.wildberries.ru/catalog/12345678/detail.aspx"
    ) == "wb"


def test_detect_marketplace_ozon() -> None:
    assert detect_marketplace(
        "https://www.ozon.ru/product/some-product-987654321/"
    ) == "ozon"


def test_detect_marketplace_avito() -> None:
    assert detect_marketplace(
        "https://www.avito.ru/moskva/odezhda/krasnoe_plate_3214567890"
    ) == "avito"


def test_detect_marketplace_unknown() -> None:
    assert detect_marketplace("https://example.com/foo") is None


def test_extract_external_id_wb() -> None:
    assert extract_external_id(
        "https://www.wildberries.ru/catalog/12345678/detail.aspx",
        "wb",
    ) == "12345678"


def test_extract_external_id_ozon() -> None:
    assert extract_external_id(
        "https://www.ozon.ru/product/krasivoe-platie-987654321/",
        "ozon",
    ) == "987654321"


def test_extract_external_id_avito() -> None:
    assert extract_external_id(
        "https://www.avito.ru/moskva/odezhda/platie_3214567890",
        "avito",
    ) == "3214567890"


def test_extract_external_id_missing() -> None:
    assert extract_external_id("https://www.wildberries.ru/", "wb") is None
