import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

import aiosqlite
from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.types import (
    KeyboardButton,
    ReplyKeyboardMarkup,
    Update,
    WebAppInfo,
)
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from database import init_db, get_or_create_user, get_user, claim_daily, apply_taps
from security import verify_init_data

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("uzcoin")

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
APP_URL = (os.getenv("APP_URL") or os.getenv("RENDER_EXTERNAL_URL", "")).strip().rstrip("/")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "").strip()
DB_PATH = os.getenv("DB_PATH", "uzcoin.db")

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN environment variable is required.")
if not APP_URL:
    raise RuntimeError("APP_URL environment variable is required, e.g. https://your-service.onrender.com")

bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()
WEB_DIR = Path(__file__).parent / "web"


@dp.message(CommandStart())
async def start(message):
    user = message.from_user
    await get_or_create_user(DB_PATH, user.id, user.username or "", user.full_name)
    keyboard = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="🎮 O‘yinni boshlash", web_app=WebAppInfo(url=APP_URL))]],
        resize_keyboard=True,
    )
    await message.answer(
        "🪙 <b>UZCOIN</b> o‘yiniga xush kelibsiz!\n\n"
        "Coin yig‘ing, topshiriqlarni bajaring va reytingda yuqorilang.",
        reply_markup=keyboard,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db(DB_PATH)
    webhook_url = f"{APP_URL}/telegram/webhook"
    await bot.set_webhook(
        url=webhook_url,
        secret_token=WEBHOOK_SECRET or None,
        allowed_updates=dp.resolve_used_update_types(),
        drop_pending_updates=True,
    )
    log.info("Webhook configured: %s", webhook_url)
    yield
    await bot.delete_webhook()
    await bot.session.close()


app = FastAPI(title="UZCOIN API", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


@app.get("/")
async def home():
    return FileResponse(WEB_DIR / "index.html")


@app.get("/health")
async def health():
    return {"status": "ok", "service": "uzcoin"}


@app.post("/telegram/webhook")
async def telegram_webhook(request: Request, x_telegram_bot_api_secret_token: str | None = Header(default=None)):
    if WEBHOOK_SECRET and x_telegram_bot_api_secret_token != WEBHOOK_SECRET:
        raise HTTPException(status_code=403, detail="Invalid webhook secret")
    try:
        update = Update.model_validate(await request.json(), context={"bot": bot})
        await dp.feed_update(bot, update)
    except Exception:
        log.exception("Could not process Telegram update")
        raise HTTPException(status_code=400, detail="Invalid update")
    return {"ok": True}


async def authenticated_user(init_data: str):
    try:
        data = verify_init_data(init_data, BOT_TOKEN)
    except (ValueError, TypeError):
        raise HTTPException(status_code=401, detail="Telegram sessiyasi tasdiqlanmadi")
    try:
        user_data = json.loads(data["user"])
        user_id = int(user_data["id"])
    except (KeyError, ValueError, TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=401, detail="Invalid Telegram user data")
    await get_or_create_user(DB_PATH, user_id, user_data.get("username", ""), user_data.get("first_name", "Player"))
    return user_id


@app.post("/api/state")
async def state(request: Request):
    body = await request.json()
    user_id = await authenticated_user(str(body.get("initData", "")))
    user = await get_user(DB_PATH, user_id)
    return user


@app.post("/api/tap")
async def tap(request: Request):
    body = await request.json()
    user_id = await authenticated_user(str(body.get("initData", "")))
    try:
        count = int(body.get("count", 1))
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid tap count")
    if count < 1 or count > 50:
        raise HTTPException(status_code=400, detail="Tap batch must be between 1 and 50")
    return await apply_taps(DB_PATH, user_id, count)


@app.post("/api/daily")
async def daily(request: Request):
    body = await request.json()
    user_id = await authenticated_user(str(body.get("initData", "")))
    result = await claim_daily(DB_PATH, user_id)
    if not result["claimed"]:
        raise HTTPException(status_code=409, detail="Daily bonus already claimed")
    return result
