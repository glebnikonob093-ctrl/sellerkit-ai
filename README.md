# SellerKit AI

Мульти-бот и Telegram Mini App для селлеров маркетплейсов (WB / Ozon / Авито /
Я.Маркет / Kaspi / Halyk Market) и реселлеров. Один Python-процесс закрывает
весь цикл подготовки карточки товара: AI-фото, копирайтер, инфографика,
видео-карточка, виртуальная примерка, аналитика конкурентов и реселл-связка
Avito → WB.

* Бот: `python-telegram-bot` 21 (long-polling)
* API/Mini App backend: FastAPI + Uvicorn (тот же процесс, что и бот)
* Frontend: React + Vite + TypeScript (`webapp/`), открывается через Telegram
  Mini App или из обычного браузера (для отладки)
* Хранилище: SQLite (dev) / Postgres (prod) через SQLAlchemy 2 async
* Биллинг: Telegram Stars + внутренний кошелёк (история операций, лимиты,
  freemium-квоты)
* Внешние сервисы (все на бесплатных тирах): Groq (Llama 3.x 70B), Google
  Gemini Flash, fal.ai, Replicate, RMBG/BiRefNet (опционально)

## Модули

| Модуль | Назначение | Бесплатный тир |
| --- | --- | --- |
| `photo` | удаление фона, замена на студию/лайфстайл, апскейл, подгонка под маркетплейс | fal.ai $5 free, Replicate $1 free |
| `copywriter` | SEO-заголовок, описание, ключи, характеристики | Groq (Llama 3.x 70B), Gemini Flash |
| `infographic` | плашки на фото, готовые шаблоны слайдов | Pillow (локально) |
| `video` | image-to-video для карточки | fal.ai / Replicate (стаб) |
| `tryon` | виртуальная примерка одежды | IDM-VTON (стаб) |
| `competitors` | парсинг карточек конкурентов + AI-резюме | ScraperAPI + Groq |

## Структура

```
bot/
  app/
    __main__.py                # точка входа (`python -m app`)
    main.py                    # оркестрация (PTB + FastAPI + lifecycle)
    config.py                  # Settings из .env
    db.py                      # SQLAlchemy engine/session
    models.py                  # таблицы users, ops, billing, assets
    migrations.py              # create_all() + ad-hoc миграции
    api.py                     # FastAPI: /api/* + /assets/* + /app/*
    handlers.py                # обработчики Telegram-бота
    auth.py                    # верификация Telegram WebApp initData
    billing.py                 # Stars + внутренний кошелёк
    pricing.py                 # каталог цен в Stars
    repos.py                   # типизированные DB-функции
    services.py                # контейнер сервисов
    storage.py                 # сохранение ассетов (local / S3)
    modules/
      photo/                   # AI-фотограф (fal.ai / Replicate / Pillow)
      copywriter/              # AI-копирайтер (Groq / Gemini / template)
      infographic/             # инфографика на Pillow
      video/                   # видео-карточка
      tryon/                   # виртуальная примерка
      competitors/             # анализ карточек конкурентов
  tests/                       # pytest юнит-тесты
webapp/                        # React + Vite Mini App
.github/workflows/             # GitHub Actions CI
```

## Локальный запуск

### Backend (бот + API)

```bash
cd bot
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                 # затем впишите BOT_TOKEN
python -m app
```

После старта бэкенд слушает `http://127.0.0.1:8000`. На этот же порт ходит
Mini App.

### Frontend (Mini App)

```bash
cd webapp
npm install
npm run dev                          # http://localhost:5173
```

В `webapp/.env` пропишите:

```
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Production-сборка кладётся в `webapp/dist/` командой `npm run build`. Бэкенд
отдаёт её по пути `/webapp/*`, поэтому Mini App можно поднимать одним
HTTPS-доменом.

## Внешние API (все опциональны)

`bot/.env` поддерживает переменные:

* `GROQ_API_KEY` — бесплатно через console.groq.com (текстовые модели)
* `GEMINI_API_KEY` — бесплатно через aistudio.google.com (фолбэк по тексту)
* `FAL_KEY` — fal.ai, $5 free (фото)
* `REPLICATE_API_TOKEN` — Replicate, $1 free (фото/видео)
* `SCRAPER_API_KEY` — scraperapi.com (анализ конкурентов)

Если ключ не задан — модуль работает в режиме `mock`/`fallback`: возвращает
правдоподобный результат, чтобы можно было прогонять интерфейсы без API.

## Биллинг

* Бесплатный тир: 5 операций фото / 5 копирайт-операций / 1 инфографика в
  сутки.
* Stars-кошелёк: при оплате через `XTR` Telegram Stars пополняется баланс,
  каждая операция списывает фиксированную цену из `pricing.py`.
* Подписки: `LITE` (299⭐/мес), `PRO` (999⭐/мес), `BUSINESS` (2990⭐/мес) —
  снимают суточные лимиты и дают пакеты Stars.

## Лицензия

MIT (см. `LICENSE`).
