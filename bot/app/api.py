"""FastAPI: REST для Mini App + раздача статики webapp + Telegram webhook.

Эндпоинты сгруппированы по модулям. Все mutating-эндпоинты требуют валидный
`X-Init-Data` (Telegram WebApp `initData`) и проводят операцию через
`BillingService`, чтобы и квоты, и Stars-биллинг проверялись в одном месте.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from fastapi import (
    APIRouter,
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.auth import TelegramWebAppUser, parse_user, verify_init_data
from app.billing import (
    InsufficientStarsError,
    QuotaExceededError,
)
from app.modules.competitors.service import (
    SUPPORTED_MARKETS,
    CompetitorCard,
    detect_marketplace,
)
from app.modules.copywriter.service import CardInputs
from app.modules.infographic.service import (
    SlideInputs,
)
from app.modules.infographic.service import (
    list_templates as list_infographic_templates,
)
from app.modules.photo.service import list_studio_presets
from app.pricing import PRICE_CATALOG, SUBSCRIPTION_TIERS
from app.repos import (
    add_asset,
    get_user_by_tg,
    list_user_operations,
    upsert_competitor_snapshot,
)
from app.services import AppServices
from app.storage import detect_image_suffix

log = logging.getLogger(__name__)


SERVICES_KEY = "sellerkit_services"


def get_services(request: Request) -> AppServices:
    services = getattr(request.app.state, SERVICES_KEY, None)
    if services is None:
        raise HTTPException(status_code=500, detail="services not initialised")
    return services


async def get_current_user(
    request: Request, services: AppServices = Depends(get_services)
) -> TelegramWebAppUser:
    init_data = request.headers.get("X-Init-Data") or ""
    if not init_data:
        # Локальная разработка без Telegram: пропускаем фейкового пользователя,
        # если переменная WEBAPP_URL пустая (значит мы за пределами TG).
        if not services.settings.webapp_url:
            return TelegramWebAppUser(
                tg_user_id=1,
                chat_id=1,
                username="dev",
                language_code="ru",
                raw={"id": 1, "username": "dev"},
            )
        raise HTTPException(status_code=401, detail="missing X-Init-Data")
    try:
        verified = verify_init_data(
            init_data, bot_token=services.settings.bot_token
        )
        return parse_user(verified)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------
class MeResponse(BaseModel):
    tg_user_id: int
    username: str | None
    subscription_tier: str
    stars_balance: int
    daily_used: dict[str, int]
    daily_limits: dict[str, int]


class CatalogResponse(BaseModel):
    prices: list[dict[str, Any]]
    subscriptions: dict[str, Any]
    studio_presets: list[dict[str, Any]]
    infographic_templates: list[dict[str, Any]]
    marketplaces: list[str]


class CopywriterRequest(BaseModel):
    action: str = Field(pattern="^(title|description|keywords|characteristics|full_card)$")
    product: str
    category: str | None = None
    brand: str | None = None
    marketplace: str = "wb"
    audience: str | None = None
    features: list[str] | None = None
    keywords_seed: list[str] | None = None
    tone: str = "neutral"


class CompetitorsRequest(BaseModel):
    urls: list[str] = Field(min_length=1, max_length=10)
    summarise: bool = True


class OperationListItem(BaseModel):
    id: int
    module: str
    action: str
    status: str
    paid_with: str
    stars_cost: int
    created_at: str
    finished_at: str | None
    output: dict[str, Any] | None


class TopupRequest(BaseModel):
    stars_amount: int = Field(ge=10, le=10000)


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
catalog_router = APIRouter(prefix="/api", tags=["catalog"])


@catalog_router.get("/catalog", response_model=CatalogResponse)
async def catalog() -> CatalogResponse:
    return CatalogResponse(
        prices=[
            {
                "key": f"{p.module}.{p.action}",
                "module": p.module,
                "action": p.action,
                "title": p.title,
                "stars_cost": p.stars_cost,
                "description": p.description,
            }
            for p in PRICE_CATALOG.values()
        ],
        subscriptions=SUBSCRIPTION_TIERS,
        studio_presets=[
            {"key": p.key, "title": p.title} for p in list_studio_presets()
        ],
        infographic_templates=[
            {"key": t.key, "title": t.title, "description": t.description}
            for t in list_infographic_templates()
        ],
        marketplaces=list(SUPPORTED_MARKETS) + ["yandex", "kaspi"],
    )


me_router = APIRouter(prefix="/api/me", tags=["me"])


@me_router.get("", response_model=MeResponse)
async def me(
    user: TelegramWebAppUser = Depends(get_current_user),
    services: AppServices = Depends(get_services),
) -> MeResponse:
    settings = services.settings
    async with services.session_factory() as session:
        # Создаём пользователя, если первый запрос пришёл из Mini App (а не /start).
        from app.repos import get_daily_count, get_or_create_user

        u = await get_or_create_user(
            session,
            tg_user_id=user.tg_user_id,
            chat_id=user.chat_id,
            username=user.username,
            language_code=user.language_code,
        )
        modules = ["photo", "copywriter", "infographic", "video", "tryon", "competitors"]
        used = {
            m: await get_daily_count(session, user_id=u.id, module=m) for m in modules
        }
        await session.commit()
    limits = {
        "photo": settings.free_daily_photo_ops,
        "copywriter": settings.free_daily_text_ops,
        "infographic": settings.free_daily_infographic_ops,
        "video": settings.free_daily_video_ops,
        "tryon": 0,
        "competitors": 0,
    }
    return MeResponse(
        tg_user_id=u.tg_user_id,
        username=u.username,
        subscription_tier=u.subscription_tier,
        stars_balance=u.stars_balance,
        daily_used=used,
        daily_limits=limits,
    )


@me_router.get("/operations", response_model=list[OperationListItem])
async def me_operations(
    user: TelegramWebAppUser = Depends(get_current_user),
    services: AppServices = Depends(get_services),
) -> list[OperationListItem]:
    async with services.session_factory() as session:
        u = await get_user_by_tg(session, user.tg_user_id)
        if u is None:
            return []
        ops = await list_user_operations(session, user_id=u.id, limit=30)
    return [
        OperationListItem(
            id=op.id,
            module=op.module,
            action=op.action,
            status=op.status,
            paid_with=op.paid_with,
            stars_cost=op.stars_cost,
            created_at=op.created_at.isoformat(),
            finished_at=op.finished_at.isoformat() if op.finished_at else None,
            output=json.loads(op.output_json) if op.output_json else None,
        )
        for op in ops
    ]


# ---------------------------------------------------------------------------
# Photo
# ---------------------------------------------------------------------------
photo_router = APIRouter(prefix="/api/photo", tags=["photo"])


def _action_key(module: str, action: str) -> str:
    key = f"{module}.{action}"
    if key not in PRICE_CATALOG:
        raise HTTPException(status_code=400, detail=f"unknown action: {key}")
    return key


async def _begin_op(
    services: AppServices,
    *,
    user: TelegramWebAppUser,
    action: str,
    inputs: dict[str, Any] | None,
):
    try:
        return await services.billing.begin(
            tg_user_id=user.tg_user_id,
            chat_id=user.chat_id,
            action_key=action,
            inputs=inputs,
            username=user.username,
            language_code=user.language_code,
        )
    except InsufficientStarsError as exc:
        raise HTTPException(status_code=402, detail=str(exc)) from exc
    except QuotaExceededError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc


def _store_image(
    services: AppServices, *, content: bytes, mime: str
) -> tuple[str, str]:
    suffix = detect_image_suffix(mime)
    stored = services.storage.save(content, suffix=suffix)
    return stored.name, stored.url_path


async def _persist_output_asset(
    services: AppServices,
    *,
    user_tg_id: int,
    operation_id: int,
    image_bytes: bytes,
    mime: str,
    width: int,
    height: int,
    extra_output: dict[str, Any] | None = None,
) -> dict[str, Any]:
    name, url_path = _store_image(services, content=image_bytes, mime=mime)
    async with services.session_factory() as session:
        u = await get_user_by_tg(session, user_tg_id)
        if u is None:
            raise HTTPException(status_code=500, detail="user vanished mid-op")
        await add_asset(
            session,
            user_id=u.id,
            operation_id=operation_id,
            kind="output",
            media_type="image",
            mime=mime,
            storage="local",
            url=url_path,
            width=width,
            height=height,
            bytes_size=len(image_bytes),
        )
        await session.commit()
    out: dict[str, Any] = {
        "asset_url": url_path,
        "asset_name": name,
        "mime": mime,
        "width": width,
        "height": height,
    }
    if extra_output:
        out.update(extra_output)
    return out


@photo_router.post("/{action}")
async def photo_process(
    action: str,
    file: UploadFile = File(...),
    preset: str = Form("white"),
    marketplace: str = Form("wb"),
    scale: int = Form(2),
    user: TelegramWebAppUser = Depends(get_current_user),
    services: AppServices = Depends(get_services),
) -> JSONResponse:
    key = _action_key("photo", action)
    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="empty file")
    op = await _begin_op(
        services,
        user=user,
        action=key,
        inputs={
            "filename": file.filename,
            "preset": preset,
            "marketplace": marketplace,
            "scale": scale,
        },
    )
    try:
        if action == "bg_remove":
            result = await services.photo.remove_background(image_bytes)
        elif action == "studio_replace":
            result = await services.photo.replace_background(
                image_bytes, preset_key=preset
            )
        elif action == "lifestyle":
            result = await services.photo.replace_background(
                image_bytes, preset_key=preset
            )
        elif action == "upscale":
            result = await services.photo.upscale(image_bytes, scale=scale)
        elif action == "fit_marketplace":
            result = services.photo.fit_marketplace(
                image_bytes, marketplace=marketplace
            )
        elif action == "batch_pack":
            result = await services.photo.batch_pack(
                image_bytes,
                preset_key=preset,
                marketplace=marketplace,
                scale=scale,
            )
        else:
            raise HTTPException(status_code=400, detail=f"unknown action: {action}")
    except HTTPException:
        await services.billing.fail(operation=op, error="bad_action", refund=True)
        raise
    except Exception as exc:  # noqa: BLE001
        log.exception("photo op failed: %s", exc)
        await services.billing.fail(operation=op, error=str(exc)[:500], refund=True)
        raise HTTPException(status_code=502, detail="upstream failure") from exc

    output = await _persist_output_asset(
        services,
        user_tg_id=user.tg_user_id,
        operation_id=op.id,
        image_bytes=result.image_bytes,
        mime=result.mime,
        width=result.width,
        height=result.height,
        extra_output={"provider": result.provider},
    )
    await services.billing.complete(operation=op, output=output)
    return JSONResponse(
        {
            "operation_id": op.id,
            "paid_with": op.paid_with,
            "stars_cost": op.stars_cost,
            "result": output,
        }
    )


# ---------------------------------------------------------------------------
# Copywriter
# ---------------------------------------------------------------------------
copy_router = APIRouter(prefix="/api/copywriter", tags=["copywriter"])


@copy_router.post("/run")
async def copywriter_run(
    payload: CopywriterRequest,
    user: TelegramWebAppUser = Depends(get_current_user),
    services: AppServices = Depends(get_services),
) -> JSONResponse:
    key = _action_key("copywriter", payload.action)
    op = await _begin_op(
        services, user=user, action=key, inputs=payload.model_dump()
    )
    inputs = CardInputs(
        product=payload.product,
        category=payload.category,
        brand=payload.brand,
        marketplace=payload.marketplace,
        audience=payload.audience,
        features=payload.features,
        keywords_seed=payload.keywords_seed,
        tone=payload.tone,
    )
    try:
        if payload.action == "title":
            res = await services.copywriter.title(inputs)
            output = {"text": res.text, "provider": res.provider, "model": res.model}
        elif payload.action == "description":
            res = await services.copywriter.description(inputs)
            output = {"text": res.text, "provider": res.provider, "model": res.model}
        elif payload.action == "keywords":
            res = await services.copywriter.keywords(inputs)
            output = {"text": res.text, "provider": res.provider, "model": res.model}
        elif payload.action == "characteristics":
            res = await services.copywriter.characteristics(inputs)
            output = {"text": res.text, "provider": res.provider, "model": res.model}
        elif payload.action == "full_card":
            card = await services.copywriter.full_card(inputs)
            output = {
                "title": card.title,
                "description": card.description,
                "keywords": card.keywords,
                "characteristics": card.characteristics,
                "provider": card.provider,
                "model": card.model,
            }
        else:
            raise HTTPException(status_code=400, detail="unknown action")
    except HTTPException:
        await services.billing.fail(operation=op, error="bad_action", refund=True)
        raise
    except Exception as exc:  # noqa: BLE001
        log.exception("copywriter op failed: %s", exc)
        await services.billing.fail(operation=op, error=str(exc)[:500], refund=True)
        raise HTTPException(status_code=502, detail="upstream failure") from exc
    await services.billing.complete(operation=op, output=output)
    return JSONResponse(
        {
            "operation_id": op.id,
            "paid_with": op.paid_with,
            "stars_cost": op.stars_cost,
            "result": output,
        }
    )


# ---------------------------------------------------------------------------
# Infographic
# ---------------------------------------------------------------------------
infographic_router = APIRouter(prefix="/api/infographic", tags=["infographic"])


@infographic_router.post("/slide")
async def infographic_slide(
    file: UploadFile | None = File(None),
    template_key: str = Form("benefits"),
    title: str = Form(...),
    bullets: str = Form(""),  # newline-separated
    accent_color: str | None = Form(None),
    user: TelegramWebAppUser = Depends(get_current_user),
    services: AppServices = Depends(get_services),
) -> JSONResponse:
    bullets_list = [b.strip() for b in bullets.splitlines() if b.strip()]
    bg_bytes = await file.read() if file is not None else None
    op = await _begin_op(
        services,
        user=user,
        action="infographic.slide",
        inputs={
            "template_key": template_key,
            "title": title,
            "bullets": bullets_list,
            "accent_color": accent_color,
        },
    )
    try:
        result = services.infographic.render_slide(
            background_image=bg_bytes,
            inputs=SlideInputs(
                template_key=template_key,
                title=title,
                bullets=bullets_list,
                accent_color=accent_color,
            ),
        )
    except Exception as exc:  # noqa: BLE001
        log.exception("infographic op failed: %s", exc)
        await services.billing.fail(operation=op, error=str(exc)[:500], refund=True)
        raise HTTPException(status_code=502, detail="render failure") from exc

    output = await _persist_output_asset(
        services,
        user_tg_id=user.tg_user_id,
        operation_id=op.id,
        image_bytes=result.image_bytes,
        mime=result.mime,
        width=result.width,
        height=result.height,
        extra_output={"provider": result.provider},
    )
    await services.billing.complete(operation=op, output=output)
    return JSONResponse(
        {
            "operation_id": op.id,
            "paid_with": op.paid_with,
            "stars_cost": op.stars_cost,
            "result": output,
        }
    )


# ---------------------------------------------------------------------------
# Video
# ---------------------------------------------------------------------------
video_router = APIRouter(prefix="/api/video", tags=["video"])


@video_router.post("/story")
async def video_story(
    file: UploadFile = File(...),
    prompt: str = Form("smooth gentle camera move, product reveal, soft studio lighting"),
    duration_sec: int = Form(5),
    user: TelegramWebAppUser = Depends(get_current_user),
    services: AppServices = Depends(get_services),
) -> JSONResponse:
    image_bytes = await file.read()
    op = await _begin_op(
        services,
        user=user,
        action="video.story",
        inputs={"prompt": prompt, "duration_sec": duration_sec},
    )
    try:
        res = await services.video.image_to_video(
            image_bytes=image_bytes, prompt=prompt, duration_sec=duration_sec
        )
    except Exception as exc:  # noqa: BLE001
        log.exception("video op failed: %s", exc)
        await services.billing.fail(operation=op, error=str(exc)[:500], refund=True)
        raise HTTPException(status_code=502, detail="upstream failure") from exc

    output = {"video_url": res.video_url, "provider": res.provider, "note": res.note}
    if res.video_url is None:
        await services.billing.fail(
            operation=op, error="provider_not_configured", refund=True
        )
    else:
        await services.billing.complete(operation=op, output=output)
    return JSONResponse(
        {
            "operation_id": op.id,
            "paid_with": op.paid_with,
            "stars_cost": op.stars_cost,
            "result": output,
        }
    )


# ---------------------------------------------------------------------------
# Try-on
# ---------------------------------------------------------------------------
tryon_router = APIRouter(prefix="/api/tryon", tags=["tryon"])


@tryon_router.post("/run")
async def tryon_run(
    person: UploadFile = File(...),
    garment: UploadFile = File(...),
    garment_type: str = Form("tops"),
    user: TelegramWebAppUser = Depends(get_current_user),
    services: AppServices = Depends(get_services),
) -> JSONResponse:
    person_bytes = await person.read()
    garment_bytes = await garment.read()
    op = await _begin_op(
        services,
        user=user,
        action="tryon.single",
        inputs={"garment_type": garment_type},
    )
    try:
        res = await services.tryon.try_on(
            person_bytes=person_bytes,
            garment_bytes=garment_bytes,
            garment_type=garment_type,
        )
    except Exception as exc:  # noqa: BLE001
        log.exception("tryon op failed: %s", exc)
        await services.billing.fail(operation=op, error=str(exc)[:500], refund=True)
        raise HTTPException(status_code=502, detail="upstream failure") from exc

    output = {"image_url": res.image_url, "provider": res.provider, "note": res.note}
    if res.image_url is None:
        await services.billing.fail(
            operation=op, error="provider_not_configured", refund=True
        )
    else:
        await services.billing.complete(operation=op, output=output)
    return JSONResponse(
        {
            "operation_id": op.id,
            "paid_with": op.paid_with,
            "stars_cost": op.stars_cost,
            "result": output,
        }
    )


# ---------------------------------------------------------------------------
# Competitors
# ---------------------------------------------------------------------------
competitors_router = APIRouter(prefix="/api/competitors", tags=["competitors"])


@competitors_router.post("/snapshot")
async def competitors_snapshot(
    payload: CompetitorsRequest,
    user: TelegramWebAppUser = Depends(get_current_user),
    services: AppServices = Depends(get_services),
) -> JSONResponse:
    op = await _begin_op(
        services,
        user=user,
        action="competitors.snapshot" if not payload.summarise else "competitors.summary",
        inputs={"urls": payload.urls, "summarise": payload.summarise},
    )
    cards: list[CompetitorCard] = []
    errors: list[dict[str, str]] = []
    for url in payload.urls:
        try:
            card = await services.competitors.fetch(url)
            cards.append(card)
        except Exception as exc:  # noqa: BLE001
            errors.append({"url": url, "error": str(exc)[:200]})

    if not cards and errors:
        await services.billing.fail(operation=op, error="all_fetches_failed", refund=True)
        raise HTTPException(status_code=502, detail={"errors": errors})

    summary: str | None = None
    if payload.summarise and cards:
        try:
            summary = await services.competitors.summarize(cards)
        except Exception as exc:  # noqa: BLE001
            log.exception("competitor summary failed: %s", exc)
            errors.append({"summary_error": str(exc)[:200]})

    async with services.session_factory() as session:
        u = await get_user_by_tg(session, user.tg_user_id)
        if u is not None:
            for card in cards:
                await upsert_competitor_snapshot(
                    session,
                    user_id=u.id,
                    marketplace=card.marketplace,
                    external_id=card.external_id,
                    payload={
                        "url": card.url,
                        "title": card.title,
                        "price": card.price,
                        "rating": card.rating,
                        "review_count": card.review_count,
                        "raw_json": None,
                        "summary": summary,
                    },
                )
        await session.commit()

    output = {
        "cards": [
            {
                "marketplace": c.marketplace,
                "external_id": c.external_id,
                "url": c.url,
                "title": c.title,
                "price": c.price,
                "rating": c.rating,
                "review_count": c.review_count,
                "description": c.description,
            }
            for c in cards
        ],
        "summary": summary,
        "errors": errors,
    }
    await services.billing.complete(operation=op, output=output)
    return JSONResponse(
        {
            "operation_id": op.id,
            "paid_with": op.paid_with,
            "stars_cost": op.stars_cost,
            "result": output,
        }
    )


@competitors_router.get("/detect")
async def competitors_detect(url: str) -> JSONResponse:
    return JSONResponse({"marketplace": detect_marketplace(url)})


# ---------------------------------------------------------------------------
# Health, assets
# ---------------------------------------------------------------------------
health_router = APIRouter(tags=["health"])


@health_router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


def build_app(services: AppServices) -> FastAPI:
    app = FastAPI(title="SellerKit AI", version="0.1.0")
    setattr(app.state, SERVICES_KEY, services)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(catalog_router)
    app.include_router(me_router)
    app.include_router(photo_router)
    app.include_router(copy_router)
    app.include_router(infographic_router)
    app.include_router(video_router)
    app.include_router(tryon_router)
    app.include_router(competitors_router)
    app.include_router(health_router)

    # Serve generated assets — local-only; in prod swap for S3/R2.
    assets_dir = services.storage._base  # noqa: SLF001 — internal path is fine here
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    # Mount built webapp at /app if dist exists.
    webapp_dist = Path(__file__).resolve().parents[2] / "webapp" / "dist"
    if webapp_dist.is_dir():
        app.mount(
            "/app",
            StaticFiles(directory=str(webapp_dist), html=True),
            name="webapp",
        )

        @app.get("/")
        async def root_redirect() -> Response:  # type: ignore[unused-ignore]
            return FileResponse(webapp_dist / "index.html")

    return app
