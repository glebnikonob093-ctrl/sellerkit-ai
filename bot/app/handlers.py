"""Telegram-bot handlers (python-telegram-bot 21).

В MVP бот — это «обёртка» над Mini App: главная команда `/start` показывает
кнопку «Открыть SellerKit AI», открывает Mini App, остальные кнопки — для
быстрых действий (баланс, помощь, тарифы) и обработки Stars-инвойсов.
"""

from __future__ import annotations

import logging

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    Update,
    WebAppInfo,
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    PreCheckoutQueryHandler,
    filters,
)

from app.billing import topup_stars
from app.pricing import SUBSCRIPTION_TIERS
from app.repos import (
    get_or_create_user,
    record_payment,
)
from app.services import AppServices

log = logging.getLogger(__name__)


_SERVICES_KEY = "sellerkit_services"


def _services(context: ContextTypes.DEFAULT_TYPE) -> AppServices:
    services = context.application.bot_data.get(_SERVICES_KEY)
    if services is None:
        raise RuntimeError("AppServices is not bound on bot_data")
    assert isinstance(services, AppServices)
    return services


def _main_menu(webapp_url: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if webapp_url:
        rows.append(
            [
                InlineKeyboardButton(
                    "🚀 Открыть SellerKit AI",
                    web_app=WebAppInfo(url=webapp_url),
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton("💰 Баланс", callback_data="me"),
            InlineKeyboardButton("🛒 Тарифы", callback_data="plans"),
        ]
    )
    rows.append(
        [
            InlineKeyboardButton("⭐️ Пополнить Stars", callback_data="topup"),
            InlineKeyboardButton("ℹ️ Помощь", callback_data="help"),
        ]
    )
    return InlineKeyboardMarkup(rows)


WELCOME_TEXT = (
    "<b>SellerKit AI</b> — фото, тексты и инфографика для карточек на "
    "Wildberries, Ozon, Авито.\n\n"
    "Что умеет бот:\n"
    "• 📸 Фото-студия — удалить фон, поставить в студию, апскейл, обрезка под маркет\n"
    "• ✍️ Копирайтер — SEO-заголовки, описания, ключи, характеристики\n"
    "• 🧱 Инфографика — слайды с преимуществами\n"
    "• 🎬 Видео-карточка — 5-секундное видео из фото\n"
    "• 👕 Виртуальная примерка — одежда на модели\n"
    "• 🔍 Анализ конкурентов — снимки карточек + AI-резюме\n\n"
    "Откройте Mini App, чтобы начать. Часть операций бесплатна каждый день, "
    "остальные — за Telegram Stars."
)


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    services = _services(context)
    if update.effective_user is None or update.effective_chat is None:
        return
    async with services.session_factory() as session:
        await get_or_create_user(
            session,
            tg_user_id=update.effective_user.id,
            chat_id=update.effective_chat.id,
            username=update.effective_user.username,
            language_code=update.effective_user.language_code,
        )
        await session.commit()
    await update.message.reply_text(  # type: ignore[union-attr]
        WELCOME_TEXT,
        reply_markup=_main_menu(services.settings.webapp_url),
        parse_mode=ParseMode.HTML,
        disable_web_page_preview=True,
    )


async def cmd_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    services = _services(context)
    if update.message is None:
        return
    await update.message.reply_text(
        "Главное меню:",
        reply_markup=_main_menu(services.settings.webapp_url),
    )


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message is None:
        return
    await update.message.reply_text(
        "Помощь:\n"
        "• /start — главное меню\n"
        "• /menu — открыть меню снова\n"
        "• /me — баланс и подписка\n"
        "• /buy — купить Stars / подписку\n"
        "• /plans — тарифы\n"
        "Если что-то не работает — напишите @glebnikonob093."
    )


async def cmd_me(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    services = _services(context)
    if update.effective_user is None or update.message is None:
        return
    async with services.session_factory() as session:
        user = await get_or_create_user(
            session,
            tg_user_id=update.effective_user.id,
            chat_id=update.effective_user.id,
            username=update.effective_user.username,
            language_code=update.effective_user.language_code,
        )
        await session.commit()
        balance = user.stars_balance
        tier = user.subscription_tier
    await update.message.reply_text(
        f"⭐️ Баланс: <b>{balance}</b> Stars\n"
        f"📦 Тариф: <b>{tier}</b>\n"
        f"Откройте Mini App, чтобы посмотреть лимиты и историю.",
        reply_markup=_main_menu(services.settings.webapp_url),
        parse_mode=ParseMode.HTML,
    )


async def cmd_plans(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message is None:
        return
    rows = []
    for key, tier in SUBSCRIPTION_TIERS.items():
        if key == "free":
            continue
        perks = "\n   ".join(f"• {p}" for p in tier["perks"])
        rows.append(
            f"<b>{tier['title']}</b> — {tier['stars_cost']}⭐/мес\n   {perks}"
        )
    await update.message.reply_text(
        "Тарифы:\n\n" + "\n\n".join(rows) + "\n\nКупить можно через /buy.",
        parse_mode=ParseMode.HTML,
    )


# ---------------------------------------------------------------------------
# Telegram Stars top-up — invoice flow
# ---------------------------------------------------------------------------
PRESET_TOPUPS_STARS = (50, 200, 500, 1500, 3000)


async def cmd_buy(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message is None:
        return
    keyboard = [
        [
            InlineKeyboardButton(f"⭐️ {amount}", callback_data=f"topup:{amount}")
            for amount in PRESET_TOPUPS_STARS[:3]
        ],
        [
            InlineKeyboardButton(f"⭐️ {amount}", callback_data=f"topup:{amount}")
            for amount in PRESET_TOPUPS_STARS[3:]
        ],
    ]
    keyboard.append(
        [InlineKeyboardButton("📦 Подписки", callback_data="plans")]
    )
    await update.message.reply_text(
        "Сколько Stars пополнить?", reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def cb_topup(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.callback_query is None or update.effective_chat is None:
        return
    query = update.callback_query
    data = query.data or ""
    await query.answer()
    if data == "topup":
        await cmd_buy(update, context)
        return
    if not data.startswith("topup:"):
        return
    try:
        amount = int(data.split(":", 1)[1])
    except ValueError:
        await query.edit_message_text("Неверная сумма")
        return
    payload = f"topup:{amount}"
    await context.bot.send_invoice(
        chat_id=update.effective_chat.id,
        title=f"Пополнение {amount} Stars",
        description="Внутренний кошелёк SellerKit AI для оплаты операций бота.",
        payload=payload,
        provider_token="",  # пусто = Telegram Stars (XTR)
        currency="XTR",
        prices=[LabeledPrice(label=f"{amount} Stars", amount=amount)],
    )


async def cb_simple(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.callback_query is None:
        return
    query = update.callback_query
    await query.answer()
    if query.data == "me":
        await cmd_me(update, context)
    elif query.data == "plans":
        await cmd_plans(update, context)
    elif query.data == "help":
        await cmd_help(update, context)


async def precheckout_handler(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    if update.pre_checkout_query is None:
        return
    await update.pre_checkout_query.answer(ok=True)


async def successful_payment_handler(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    services = _services(context)
    if update.message is None or update.effective_user is None:
        return
    payment = update.message.successful_payment
    if payment is None:
        return
    async with services.session_factory() as session:
        user = await get_or_create_user(
            session,
            tg_user_id=update.effective_user.id,
            chat_id=update.effective_user.id,
            username=update.effective_user.username,
            language_code=update.effective_user.language_code,
        )
        stars_amount = int(payment.total_amount)
        new_balance = await topup_stars(
            session, user_id=user.id, stars_amount=stars_amount
        )
        await record_payment(
            session,
            user_id=user.id,
            stars_amount=stars_amount,
            kind="topup",
            payload=payment.invoice_payload,
            telegram_payment_charge_id=payment.telegram_payment_charge_id,
            provider_payment_charge_id=payment.provider_payment_charge_id,
        )
        await session.commit()
    await update.message.reply_text(
        f"✅ Зачислено <b>{stars_amount}</b> Stars. Новый баланс: "
        f"<b>{new_balance}</b>.",
        parse_mode=ParseMode.HTML,
        reply_markup=_main_menu(services.settings.webapp_url),
    )


async def fallback_text(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    services = _services(context)
    if update.message is None:
        return
    await update.message.reply_text(
        "Я бот SellerKit AI. Откройте Mini App, чтобы запустить операции 👇",
        reply_markup=_main_menu(services.settings.webapp_url),
    )


def register_handlers(app: Application, services: AppServices) -> None:
    app.bot_data[_SERVICES_KEY] = services
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("menu", cmd_menu))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("me", cmd_me))
    app.add_handler(CommandHandler("plans", cmd_plans))
    app.add_handler(CommandHandler("buy", cmd_buy))

    app.add_handler(CallbackQueryHandler(cb_topup, pattern=r"^topup(?::\d+)?$"))
    app.add_handler(
        CallbackQueryHandler(cb_simple, pattern=r"^(me|plans|help)$")
    )

    app.add_handler(PreCheckoutQueryHandler(precheckout_handler))
    app.add_handler(
        MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment_handler)
    )
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, fallback_text)
    )
