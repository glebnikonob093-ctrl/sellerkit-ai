"""Copywriter: парсинг JSON и списков ключей из ответов LLM."""

from __future__ import annotations

from app.modules.copywriter.service import parse_json_chars, parse_keyword_list


def test_parse_keyword_list_from_commas() -> None:
    raw = "красное платье, женское платье, длинное платье"
    parts = parse_keyword_list(raw)
    assert parts == ["красное платье", "женское платье", "длинное платье"]


def test_parse_keyword_list_from_newlines() -> None:
    raw = "1. красное платье\n2. женское платье\n3. длинное платье"
    parts = parse_keyword_list(raw)
    assert parts == ["красное платье", "женское платье", "длинное платье"]


def test_parse_keyword_list_strips_bullet_chars() -> None:
    raw = "- красное\n• длинное\n* женское"
    parts = parse_keyword_list(raw)
    assert parts == ["красное", "длинное", "женское"]


def test_parse_keyword_list_empty() -> None:
    assert parse_keyword_list("") == []


def test_parse_json_chars_plain_object() -> None:
    raw = '{"Цвет": "красный", "Материал": "хлопок"}'
    parsed = parse_json_chars(raw)
    assert parsed == {"Цвет": "красный", "Материал": "хлопок"}


def test_parse_json_chars_strips_markdown_fences() -> None:
    raw = '```json\n{"Бренд": "ACME"}\n```'
    parsed = parse_json_chars(raw)
    assert parsed == {"Бренд": "ACME"}


def test_parse_json_chars_invalid_returns_empty() -> None:
    assert parse_json_chars("not json") == {}


def test_parse_json_chars_non_object_returns_empty() -> None:
    assert parse_json_chars('["a", "b"]') == {}
