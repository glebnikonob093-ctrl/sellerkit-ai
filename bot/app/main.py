"""Сборка приложения: PTB-бот + FastAPI-сервер в одном процессе.

Архитектурный приём (как в `avito-reseller-bot`):

* PTB Application запускается через `Application.run_polling()` — он сам
  поднимает event loop.
* FastAPI крутится в фоновом таске на том же loop через `uvicorn.Server`.
* `_post_init` инициализирует БД и стартует API; `_post_shutdown` закрывает
  всё аккуратно. Один процесс, один лог, один Dockerfile.
"""

from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path

import uvicorn
from dotenv import load_dotenv
from telegram import BotCommand
from telegram.ext import Application

from app.api import build_app
from app.config import Settings, load_settings
from app.db import create_engine, create_session_factory, ping_db
from app.handlers import register_handlers
from app.migrations import create_all
from app.services import AppServices, build_services

log = logging.getLogger("sellerkit")


def _configure_logging() -> None:
    level = os.getenv("LOG_LEVEL", "INFO").upper()
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


async def _post_init(application: Application) -> None:
    settings: Settings = application.bot_data["settings"]
    services: AppServices = application.bot_data["services"]

    Path("./data").mkdir(parents=True, exist_ok=True)
    await create_all(services.engine)
    await ping_db(services.engine)
    log.info("DB ready: %s", settings.database_url)

    await application.bot.set_my_commands(
        [
            BotCommand("start", "Главное меню"),
            BotCommand("menu", "Открыть меню"),
            BotCommand("me", "Баланс и подписка"),
            BotCommand("buy", "Купить Stars"),
            BotCommand("plans", "Тарифы"),
            BotCommand("help", "Помощь"),
        ]
    )

    api = build_app(services)
    config = uvicorn.Config(
        api,
        host=settings.api_host,
        port=settings.api_port,
        log_level=os.getenv("API_LOG_LEVEL", "info"),
        loop="asyncio",
        lifespan="on",
    )
    server = uvicorn.Server(config)
    application.bot_data["api_server"] = server
    application.bot_data["api_task"] = asyncio.create_task(server.serve())
    log.info("API listening on %s:%s", settings.api_host, settings.api_port)


async def _post_shutdown(application: Application) -> None:
    server: uvicorn.Server | None = application.bot_data.get("api_server")
    if server is not None:
        server.should_exit = True
    task: asyncio.Task | None = application.bot_data.get("api_task")
    if task is not None:
        try:
            await asyncio.wait_for(task, timeout=10)
        except TimeoutError:
            task.cancel()
    services: AppServices | None = application.bot_data.get("services")
    if services is not None:
        await services.engine.dispose()


def build_application() -> Application:
    load_dotenv()
    _configure_logging()
    settings = load_settings()

    engine = create_engine(settings.database_url)
    session_factory = create_session_factory(engine)
    services = build_services(settings, engine, session_factory)

    builder = Application.builder().token(settings.bot_token)
    if settings.telegram_proxy_url:
        builder = builder.base_url(settings.telegram_proxy_url)
    application = (
        builder.post_init(_post_init).post_shutdown(_post_shutdown).build()
    )
    application.bot_data["settings"] = settings
    application.bot_data["services"] = services
    register_handlers(application, services)
    return application


def main() -> None:
    application = build_application()
    application.run_polling(close_loop=False)


if __name__ == "__main__":
    main()
