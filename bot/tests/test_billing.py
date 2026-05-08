"""Биллинг: free-квота → Stars → InsufficientStarsError + refund при ошибке."""

from __future__ import annotations

import pytest

from app.billing import (
    InsufficientStarsError,
    begin_operation,
    complete_operation,
    fail_operation,
    topup_stars,
)
from app.config import Settings
from app.repos import get_or_create_user


@pytest.mark.asyncio
async def test_first_operation_uses_free_quota(
    db_session, settings: Settings
) -> None:
    op = await begin_operation(
        db_session,
        tg_user_id=42,
        chat_id=42,
        action_key="photo.bg_remove",
        inputs={"foo": "bar"},
        settings=settings,
    )
    assert op.paid_with == "free"
    assert op.stars_cost == 0
    assert op.module == "photo"
    assert op.action == "bg_remove"
    assert op.input_json is not None
    assert "foo" in op.input_json


@pytest.mark.asyncio
async def test_quota_exhausted_then_stars_charged(
    db_session, settings: Settings
) -> None:
    user = await get_or_create_user(db_session, tg_user_id=43, chat_id=43)
    await topup_stars(db_session, user_id=user.id, stars_amount=100)

    for _ in range(settings.free_daily_photo_ops):
        op = await begin_operation(
            db_session,
            tg_user_id=43,
            chat_id=43,
            action_key="photo.bg_remove",
            inputs=None,
            settings=settings,
        )
        assert op.paid_with == "free"

    paid_op = await begin_operation(
        db_session,
        tg_user_id=43,
        chat_id=43,
        action_key="photo.bg_remove",
        inputs=None,
        settings=settings,
    )
    assert paid_op.paid_with == "stars"
    assert paid_op.stars_cost > 0

    await db_session.refresh(user)
    assert user.stars_balance == 100 - paid_op.stars_cost


@pytest.mark.asyncio
async def test_insufficient_stars_raises(
    db_session, settings: Settings
) -> None:
    user = await get_or_create_user(db_session, tg_user_id=44, chat_id=44)
    # Force quota exhausted by setting balance=0 and consuming all free ops.
    for _ in range(settings.free_daily_photo_ops):
        await begin_operation(
            db_session,
            tg_user_id=44,
            chat_id=44,
            action_key="photo.bg_remove",
            inputs=None,
            settings=settings,
        )
    with pytest.raises(InsufficientStarsError):
        await begin_operation(
            db_session,
            tg_user_id=44,
            chat_id=44,
            action_key="photo.bg_remove",
            inputs=None,
            settings=settings,
        )
    await db_session.refresh(user)
    assert user.stars_balance == 0


@pytest.mark.asyncio
async def test_fail_operation_refunds_stars(
    db_session, settings: Settings
) -> None:
    user = await get_or_create_user(db_session, tg_user_id=45, chat_id=45)
    await topup_stars(db_session, user_id=user.id, stars_amount=50)
    # Burn through free quota first.
    for _ in range(settings.free_daily_photo_ops):
        await begin_operation(
            db_session,
            tg_user_id=45,
            chat_id=45,
            action_key="photo.bg_remove",
            inputs=None,
            settings=settings,
        )
    paid_op = await begin_operation(
        db_session,
        tg_user_id=45,
        chat_id=45,
        action_key="photo.bg_remove",
        inputs=None,
        settings=settings,
    )
    await db_session.refresh(user)
    after_charge = user.stars_balance
    assert after_charge < 50

    await fail_operation(
        db_session, operation=paid_op, error="provider failed"
    )
    await db_session.refresh(user)
    assert user.stars_balance == after_charge + paid_op.stars_cost


@pytest.mark.asyncio
async def test_complete_operation_marks_done(
    db_session, settings: Settings
) -> None:
    op = await begin_operation(
        db_session,
        tg_user_id=46,
        chat_id=46,
        action_key="copywriter.title",
        inputs=None,
        settings=settings,
    )
    await complete_operation(
        db_session, operation=op, output={"text": "Hello"}
    )
    await db_session.refresh(op)
    assert op.status == "done"
    assert op.output_json is not None
    assert "Hello" in op.output_json
