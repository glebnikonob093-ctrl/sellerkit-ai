from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tg_user_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, index=True)
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    language_code: Mapped[str | None] = mapped_column(String(8), nullable=True)
    role: Mapped[str] = mapped_column(String(20), default="user")
    subscription_tier: Mapped[str] = mapped_column(String(20), default="free")
    stars_balance: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    operations: Mapped[list[Operation]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    payments: Mapped[list[Payment]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Operation(Base):
    """One billable action: photo edit, copywriter call, infographic, etc."""

    __tablename__ = "operations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)

    # Module (photo/copywriter/infographic/video/tryon/competitors)
    module: Mapped[str] = mapped_column(String(32), index=True)
    # Specific action key from pricing.PRICE_CATALOG
    action: Mapped[str] = mapped_column(String(64), index=True)

    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    # 'free' | 'stars' — how this op was paid for
    paid_with: Mapped[str] = mapped_column(String(16), default="free")
    stars_cost: Mapped[int] = mapped_column(Integer, default=0)

    # Inputs/outputs are stored as small JSON strings (Text). For large blobs we
    # save URLs into Asset rows.
    input_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    user: Mapped[User] = relationship(back_populates="operations")
    assets: Mapped[list[Asset]] = relationship(
        back_populates="operation", cascade="all, delete-orphan"
    )


class Asset(Base):
    """Persistent file (image, video, slide) produced by an operation."""

    __tablename__ = "assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    operation_id: Mapped[int | None] = mapped_column(
        ForeignKey("operations.id"), index=True, nullable=True
    )

    kind: Mapped[str] = mapped_column(String(20))  # input|output
    media_type: Mapped[str] = mapped_column(String(20))  # image|video|file
    mime: Mapped[str] = mapped_column(String(80), default="application/octet-stream")
    storage: Mapped[str] = mapped_column(String(20), default="local")  # local|r2|s3
    url: Mapped[str] = mapped_column(String(800))
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bytes_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    operation: Mapped[Operation | None] = relationship(back_populates="assets")


class Payment(Base):
    """Record of Telegram Stars top-ups and subscription payments."""

    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)

    provider: Mapped[str] = mapped_column(String(20), default="telegram_stars")
    kind: Mapped[str] = mapped_column(String(20), default="topup")  # topup|subscription
    stars_amount: Mapped[int] = mapped_column(Integer)
    payload: Mapped[str | None] = mapped_column(String(200), nullable=True)
    telegram_payment_charge_id: Mapped[str | None] = mapped_column(
        String(200), nullable=True, index=True
    )
    provider_payment_charge_id: Mapped[str | None] = mapped_column(
        String(200), nullable=True
    )
    status: Mapped[str] = mapped_column(String(20), default="paid")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    user: Mapped[User] = relationship(back_populates="payments")

    __table_args__ = (
        UniqueConstraint(
            "telegram_payment_charge_id",
            name="uq_payment_telegram_charge_id",
        ),
    )


class DailyUsage(Base):
    """Per-user / per-module counter that resets every UTC day. Used for free
    quota enforcement without scanning Operation table on each call."""

    __tablename__ = "daily_usage"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    module: Mapped[str] = mapped_column(String(32))
    yyyymmdd: Mapped[str] = mapped_column(String(8), index=True)  # e.g. 20260115
    count: Mapped[int] = mapped_column(Integer, default=0)

    __table_args__ = (
        UniqueConstraint("user_id", "module", "yyyymmdd", name="uq_daily_usage"),
        Index("ix_daily_usage_lookup", "user_id", "module", "yyyymmdd"),
    )


class BrandKit(Base):
    """Saved brand assets a user can reuse across operations."""

    __tablename__ = "brand_kits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(120), default="default")
    primary_color: Mapped[str] = mapped_column(String(16), default="#FF5A1F")
    secondary_color: Mapped[str] = mapped_column(String(16), default="#101828")
    font_family: Mapped[str] = mapped_column(String(120), default="Inter")
    logo_url: Mapped[str | None] = mapped_column(String(800), nullable=True)
    voice_tone: Mapped[str] = mapped_column(String(40), default="neutral")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_brand_kit_user_name"),
    )


class CompetitorSnapshot(Base):
    """Cached parse of a competitor's marketplace card for the analytics module."""

    __tablename__ = "competitor_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    marketplace: Mapped[str] = mapped_column(String(20), index=True)  # wb|ozon|avito
    external_id: Mapped[str] = mapped_column(String(80), index=True)
    url: Mapped[str] = mapped_column(String(500))
    title: Mapped[str | None] = mapped_column(String(300), nullable=True)
    price: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rating: Mapped[float | None] = mapped_column(nullable=True)
    review_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    raw_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint(
            "user_id", "marketplace", "external_id", name="uq_competitor_snapshot"
        ),
    )
