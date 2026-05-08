"""Проверка Telegram WebApp initData (HMAC-SHA256).

Документация: https://core.telegram.org/bots/webapps#validating-data-received-via-the-web-app
"""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qsl


@dataclass(frozen=True)
class TelegramWebAppUser:
    tg_user_id: int
    chat_id: int
    username: str | None
    language_code: str | None
    raw: dict[str, Any]


def verify_init_data(init_data: str, *, bot_token: str) -> dict[str, str]:
    """Парсит initData и проверяет HMAC. Возвращает поля или поднимает ValueError."""
    if not init_data:
        raise ValueError("empty init_data")
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = pairs.pop("hash", None)
    if received_hash is None:
        raise ValueError("missing hash")
    data_check_string = "\n".join(
        f"{k}={pairs[k]}" for k in sorted(pairs.keys())
    )
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected = hmac.new(
        secret_key, data_check_string.encode(), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(expected, received_hash):
        raise ValueError("bad hash")
    return pairs


def parse_user(verified: dict[str, str]) -> TelegramWebAppUser:
    user_raw = verified.get("user")
    if not user_raw:
        raise ValueError("missing user payload")
    user = json.loads(user_raw)
    tg_user_id = int(user["id"])
    return TelegramWebAppUser(
        tg_user_id=tg_user_id,
        chat_id=tg_user_id,  # private chats only in MVP
        username=user.get("username"),
        language_code=user.get("language_code"),
        raw=user,
    )
