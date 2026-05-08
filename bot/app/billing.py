"""Биллинг операций: проверка квот, списание Stars, создание Operation.

Логика выбора оплаты:

1. Если у пользователя ещё есть бесплатные слоты в дневной квоте по этому
   модулю — списываем со счёта `free` (`paid_with='free'`, `stars_cost=0`).
2. Иначе пытаемся списать Stars из внутреннего баланса (`paid_with='stars'`).
3. Если Stars не хватает — поднимается `InsufficientStarsError`, наружу
   возвращается понятный код, чтобы UI предложил пополнить кошелёк.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.models import Operation
from app.pricing import PriceItem, get_price
from app.repos import (
    adjust_stars_balance,
    create_operation,
    finish_operation,
    get_daily_count,
    get_or_create_user,
    increment_daily_count,
)


class BillingError(Exception):
    pass


class InsufficientStarsError(BillingError):
    pass


class QuotaExceededError(BillingError):
    pass


@dataclass(frozen=True)
class ChargeDecision:
    paid_with: str  # 'free' | 'stars'
    stars_cost: int
    daily_limit: int
    daily_used: int


def _free_limit(module: str, settings: Settings) -> int:
    return {
        "photo": settings.free_daily_photo_ops,
        "copywriter": settings.free_daily_text_ops,
        "infographic": settings.free_daily_infographic_ops,
        "video": settings.free_daily_video_ops,
        "tryon": 0,
        "competitors": 0,
    }.get(module, 0)


async def decide_charge(
    session: AsyncSession,
    *,
    user_id: int,
    price: PriceItem,
    settings: Settings,
) -> ChargeDecision:
    """Pick payment method without yet committing — handy for previews."""
    daily_limit = _free_limit(price.module, settings)
    daily_used = await get_daily_count(session, user_id=user_id, module=price.module)
    if daily_used < daily_limit:
        return ChargeDecision(
            paid_with="free",
            stars_cost=0,
            daily_limit=daily_limit,
            daily_used=daily_used,
        )
    return ChargeDecision(
        paid_with="stars",
        stars_cost=price.stars_cost,
        daily_limit=daily_limit,
        daily_used=daily_used,
    )


async def begin_operation(
    session: AsyncSession,
    *,
    tg_user_id: int,
    chat_id: int,
    action_key: str,
    inputs: dict[str, Any] | None,
    settings: Settings,
    username: str | None = None,
    language_code: str | None = None,
) -> Operation:
    """Validate quotas, charge user (free or Stars), create pending Operation."""
    price = get_price(action_key)
    user = await get_or_create_user(
        session,
        tg_user_id=tg_user_id,
        chat_id=chat_id,
        username=username,
        language_code=language_code,
    )
    decision = await decide_charge(
        session, user_id=user.id, price=price, settings=settings
    )
    if decision.paid_with == "free":
        await increment_daily_count(session, user_id=user.id, module=price.module)
    else:
        if user.stars_balance < price.stars_cost:
            raise InsufficientStarsError(
                f"need {price.stars_cost} stars, have {user.stars_balance}"
            )
        await adjust_stars_balance(
            session, user_id=user.id, delta=-price.stars_cost
        )
    op = await create_operation(
        session,
        user_id=user.id,
        module=price.module,
        action=price.action,
        paid_with=decision.paid_with,
        stars_cost=decision.stars_cost,
        input_json=json.dumps(inputs, ensure_ascii=False) if inputs else None,
    )
    return op


async def complete_operation(
    session: AsyncSession,
    *,
    operation: Operation,
    output: dict[str, Any] | None = None,
) -> None:
    await finish_operation(
        session,
        operation_id=operation.id,
        output_json=json.dumps(output, ensure_ascii=False) if output else None,
    )


async def fail_operation(
    session: AsyncSession,
    *,
    operation: Operation,
    error: str,
    refund: bool = True,
) -> None:
    await finish_operation(
        session, operation_id=operation.id, error=error
    )
    if refund and operation.paid_with == "stars" and operation.stars_cost:
        await adjust_stars_balance(
            session, user_id=operation.user_id, delta=operation.stars_cost
        )
    if refund and operation.paid_with == "free":
        # Не "возвращаем" одну единицу квоты, чтобы не плодить тонкие
        # инкременты в горячем пути. Это допустимо, потому что free-ops дёшевы
        # и пользователь обычно повторяет операцию сразу.
        pass


async def topup_stars(
    session: AsyncSession,
    *,
    user_id: int,
    stars_amount: int,
) -> int:
    return await adjust_stars_balance(session, user_id=user_id, delta=stars_amount)


# Convenience wrapper for code that has a session_factory but no session yet.
class BillingService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        settings: Settings,
    ) -> None:
        self._sf = session_factory
        self._settings = settings

    async def begin(
        self,
        *,
        tg_user_id: int,
        chat_id: int,
        action_key: str,
        inputs: dict[str, Any] | None,
        username: str | None = None,
        language_code: str | None = None,
    ) -> Operation:
        async with self._sf() as session:
            op = await begin_operation(
                session,
                tg_user_id=tg_user_id,
                chat_id=chat_id,
                action_key=action_key,
                inputs=inputs,
                settings=self._settings,
                username=username,
                language_code=language_code,
            )
            await session.commit()
            return op

    async def complete(
        self, *, operation: Operation, output: dict[str, Any] | None = None
    ) -> None:
        async with self._sf() as session:
            await complete_operation(session, operation=operation, output=output)
            await session.commit()

    async def fail(
        self, *, operation: Operation, error: str, refund: bool = True
    ) -> None:
        async with self._sf() as session:
            await fail_operation(
                session, operation=operation, error=error, refund=refund
            )
            await session.commit()
