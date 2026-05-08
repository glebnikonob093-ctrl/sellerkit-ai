"""Типизированные DB-функции — единственное место, где пишутся SQL-запросы."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import (
    Asset,
    BrandKit,
    CompetitorSnapshot,
    DailyUsage,
    Operation,
    Payment,
    User,
)


async def get_or_create_user(
    session: AsyncSession,
    *,
    tg_user_id: int,
    chat_id: int,
    username: str | None = None,
    language_code: str | None = None,
) -> User:
    res = await session.execute(select(User).where(User.tg_user_id == tg_user_id))
    user = res.scalar_one_or_none()
    if user is not None:
        # keep mutable fields fresh
        changed = False
        if user.chat_id != chat_id:
            user.chat_id = chat_id
            changed = True
        if username is not None and user.username != username:
            user.username = username
            changed = True
        if language_code is not None and user.language_code != language_code:
            user.language_code = language_code
            changed = True
        if changed:
            await session.flush()
        return user
    user = User(
        tg_user_id=tg_user_id,
        chat_id=chat_id,
        username=username,
        language_code=language_code,
    )
    session.add(user)
    await session.flush()
    return user


async def get_user_by_tg(session: AsyncSession, tg_user_id: int) -> User | None:
    res = await session.execute(select(User).where(User.tg_user_id == tg_user_id))
    return res.scalar_one_or_none()


def _today_yyyymmdd() -> str:
    return datetime.now(UTC).strftime("%Y%m%d")


async def get_daily_count(session: AsyncSession, *, user_id: int, module: str) -> int:
    yyyymmdd = _today_yyyymmdd()
    res = await session.execute(
        select(DailyUsage.count).where(
            DailyUsage.user_id == user_id,
            DailyUsage.module == module,
            DailyUsage.yyyymmdd == yyyymmdd,
        )
    )
    row = res.scalar_one_or_none()
    return int(row or 0)


async def increment_daily_count(
    session: AsyncSession, *, user_id: int, module: str
) -> int:
    yyyymmdd = _today_yyyymmdd()
    res = await session.execute(
        select(DailyUsage).where(
            DailyUsage.user_id == user_id,
            DailyUsage.module == module,
            DailyUsage.yyyymmdd == yyyymmdd,
        )
    )
    row = res.scalar_one_or_none()
    if row is None:
        row = DailyUsage(
            user_id=user_id, module=module, yyyymmdd=yyyymmdd, count=1
        )
        session.add(row)
        await session.flush()
        return 1
    row.count += 1
    await session.flush()
    return row.count


async def adjust_stars_balance(
    session: AsyncSession, *, user_id: int, delta: int
) -> int:
    res = await session.execute(select(User).where(User.id == user_id))
    user = res.scalar_one()
    new_balance = user.stars_balance + delta
    if new_balance < 0:
        raise ValueError("insufficient stars balance")
    user.stars_balance = new_balance
    await session.flush()
    return new_balance


async def record_payment(
    session: AsyncSession,
    *,
    user_id: int,
    stars_amount: int,
    kind: str = "topup",
    payload: str | None = None,
    telegram_payment_charge_id: str | None = None,
    provider_payment_charge_id: str | None = None,
) -> Payment:
    payment = Payment(
        user_id=user_id,
        kind=kind,
        stars_amount=stars_amount,
        payload=payload,
        telegram_payment_charge_id=telegram_payment_charge_id,
        provider_payment_charge_id=provider_payment_charge_id,
    )
    session.add(payment)
    await session.flush()
    return payment


async def create_operation(
    session: AsyncSession,
    *,
    user_id: int,
    module: str,
    action: str,
    paid_with: str,
    stars_cost: int,
    input_json: str | None = None,
) -> Operation:
    op = Operation(
        user_id=user_id,
        module=module,
        action=action,
        paid_with=paid_with,
        stars_cost=stars_cost,
        input_json=input_json,
    )
    session.add(op)
    await session.flush()
    return op


async def finish_operation(
    session: AsyncSession,
    *,
    operation_id: int,
    output_json: str | None = None,
    error: str | None = None,
) -> None:
    status = "error" if error else "done"
    await session.execute(
        update(Operation)
        .where(Operation.id == operation_id)
        .values(
            status=status,
            output_json=output_json,
            error=error,
            finished_at=datetime.utcnow(),
        )
    )


async def list_user_operations(
    session: AsyncSession, *, user_id: int, limit: int = 20
) -> list[Operation]:
    res = await session.execute(
        select(Operation)
        .where(Operation.user_id == user_id)
        .order_by(Operation.created_at.desc())
        .limit(limit)
    )
    return list(res.scalars().all())


async def add_asset(
    session: AsyncSession,
    *,
    user_id: int,
    operation_id: int | None,
    kind: str,
    media_type: str,
    mime: str,
    storage: str,
    url: str,
    width: int | None = None,
    height: int | None = None,
    bytes_size: int | None = None,
) -> Asset:
    asset = Asset(
        user_id=user_id,
        operation_id=operation_id,
        kind=kind,
        media_type=media_type,
        mime=mime,
        storage=storage,
        url=url,
        width=width,
        height=height,
        bytes_size=bytes_size,
    )
    session.add(asset)
    await session.flush()
    return asset


async def get_or_create_default_brand_kit(
    session: AsyncSession, *, user_id: int
) -> BrandKit:
    res = await session.execute(
        select(BrandKit).where(
            BrandKit.user_id == user_id, BrandKit.name == "default"
        )
    )
    bk = res.scalar_one_or_none()
    if bk is not None:
        return bk
    bk = BrandKit(user_id=user_id, name="default")
    session.add(bk)
    await session.flush()
    return bk


async def upsert_competitor_snapshot(
    session: AsyncSession,
    *,
    user_id: int,
    marketplace: str,
    external_id: str,
    payload: dict[str, Any],
) -> CompetitorSnapshot:
    res = await session.execute(
        select(CompetitorSnapshot).where(
            CompetitorSnapshot.user_id == user_id,
            CompetitorSnapshot.marketplace == marketplace,
            CompetitorSnapshot.external_id == external_id,
        )
    )
    snap = res.scalar_one_or_none()
    fields = {
        "url": payload.get("url", ""),
        "title": payload.get("title"),
        "price": payload.get("price"),
        "rating": payload.get("rating"),
        "review_count": payload.get("review_count"),
        "raw_json": payload.get("raw_json"),
        "summary": payload.get("summary"),
        "fetched_at": datetime.utcnow(),
    }
    if snap is None:
        snap = CompetitorSnapshot(
            user_id=user_id,
            marketplace=marketplace,
            external_id=external_id,
            **fields,
        )
        session.add(snap)
    else:
        for k, v in fields.items():
            setattr(snap, k, v)
    await session.flush()
    return snap


async def session_factory_to_session(
    factory: async_sessionmaker[AsyncSession],
) -> AsyncSession:
    """Helper used in places where a one-off session is needed."""
    return factory()
