import logging
import os

import httpx
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatType
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("smart-key-bot")

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
OWNER_ID = os.getenv("TELEGRAM_OWNER_ID", "").strip()
ADMIN_TOKEN = os.getenv("SMART_ADMIN_TOKEN", "").strip()
API_BASE = os.getenv(
    "API_BASE_URL", "https://smart-chat-api-production.up.railway.app"
).strip().rstrip("/")


def is_owner(update: Update) -> bool:
    user = update.effective_user
    return bool(user and OWNER_ID.isdigit() and str(user.id) == OWNER_ID)


async def private_owner(update: Update) -> bool:
    if not update.effective_chat or update.effective_chat.type != ChatType.PRIVATE:
        if update.effective_message:
            await update.effective_message.reply_text("Security ke liye bot ko private chat mein use karein.")
        return False
    if not is_owner(update):
        if update.effective_message:
            await update.effective_message.reply_text("⛔ Access denied. Ye owner-only bot hai.")
        return False
    return True


async def api_request(method: str, path: str, **kwargs):
    headers = {"X-Admin-Token": ADMIN_TOKEN}
    async with httpx.AsyncClient(timeout=25) as client:
        response = await client.request(
            method, f"{API_BASE}{path}", headers=headers, **kwargs
        )
        response.raise_for_status()
        return response.json()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await private_owner(update):
        return
    keyboard = [
        [
            InlineKeyboardButton("🟢 Generate Chat Key", callback_data="generate:chat"),
            InlineKeyboardButton("🟢 Generate Music Key", callback_data="generate:music"),
        ],
        [
            InlineKeyboardButton("🔵 My Keys", callback_data="mykeys"),
            InlineKeyboardButton("🔴 Delete Key", callback_data="delete_help"),
        ],
        [InlineKeyboardButton("🟠 API Status", callback_data="status")],
        [
            InlineKeyboardButton("🧡 Owner", url="https://t.me/SMART_OPll"),
            InlineKeyboardButton("🌸 Premium Plans", url="https://t.me/SMART_OPll"),
        ],
        [
            InlineKeyboardButton("💚 Support Group", url="https://t.me/SMART_MUSIC_SUPPORT"),
            InlineKeyboardButton("🩵 Channel", url="https://t.me/GIRLS_BOYS_DP_STYLISH"),
        ],
    ]
    await update.effective_message.reply_text(
        "🤖 SMART API KEY MANAGER\n\n"
        "🔐 Owner-only API key control panel\n\n"
        "/generate - Nayi API key banayein\n"
        "/mykeys - Apni keys dekhein\n"
        "/delete KEY_ID - Key delete karein\n"
        "/help - Commands dekhein\n\n"
        f"Owner ID: {OWNER_ID}\n"
        "Owner: @SMART_OPll",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await start(update, context)


async def generate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await private_owner(update):
        return
    label = "telegram-bot"
    if context.args:
        label = " ".join(context.args)[:64].strip()
    try:
        data = await api_request("POST", "/admin/keys", json={"label": label})
        key = data.get("api_key")
        if not key:
            await update.effective_message.reply_text("❌ API ne key return nahi ki. Railway logs check karein.")
            return
        await update.effective_message.reply_text(
            "✅ Nayi SMART API Key ban gayi!\n\n"
            f"Label: {data.get('label', label)}\n"
            f"API Key:\n{key}\n\n"
            "⚠️ Ise abhi copy karke private jagah save karein. "
            "Bot ise dobara nahi dikha sakta. Kisi ko forward na karein."
        )
    except httpx.HTTPStatusError as exc:
        log.warning("Key create failed with HTTP %s", exc.response.status_code)
        await update.effective_message.reply_text(
            f"❌ API error: HTTP {exc.response.status_code}. Admin token aur API status check karein."
        )
    except httpx.HTTPError:
        log.exception("Key create request failed")
        await update.effective_message.reply_text("❌ SMART-CHAT-API se connection nahi ho paya.")


async def mykeys(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await private_owner(update):
        return
    try:
        data = await api_request("GET", "/admin/keys")
        keys = data.get("keys", [])
        if not keys:
            await update.effective_message.reply_text("Abhi koi API key nahi bani hai.")
            return
        lines = ["🔑 SMART API KEYS (full keys yahan nahi dikhengi):"]
        for item in keys[:50]:
            lines.append(
                f"ID: {item.get('id')} | {item.get('label')} | "
                f"{item.get('key_prefix')}… | {item.get('created_at')}"
            )
        await update.effective_message.reply_text("\n".join(lines))
    except httpx.HTTPStatusError as exc:
        log.warning("Key list failed with HTTP %s", exc.response.status_code)
        await update.effective_message.reply_text(
            f"❌ API error: HTTP {exc.response.status_code}. Admin token check karein."
        )
    except httpx.HTTPError:
        log.exception("Key list request failed")
        await update.effective_message.reply_text("❌ SMART-CHAT-API se connection nahi ho paya.")


async def delete(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await private_owner(update):
        return
    if len(context.args) != 1 or not context.args[0].isdigit():
        await update.effective_message.reply_text("Use: /delete KEY_ID\nID dekhne ke liye /mykeys")
        return
    key_id = int(context.args[0])
    try:
        await api_request("DELETE", f"/admin/keys/{key_id}")
        await update.effective_message.reply_text(f"✅ API Key ID {key_id} delete ho gayi.")
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            await update.effective_message.reply_text("❌ Ye Key ID nahi mili.")
        else:
            log.warning("Key delete failed with HTTP %s", exc.response.status_code)
            await update.effective_message.reply_text(f"❌ API error: HTTP {exc.response.status_code}.")
    except httpx.HTTPError:
        log.exception("Key delete request failed")
        await update.effective_message.reply_text("❌ SMART-CHAT-API se connection nahi ho paya.")



async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await private_owner(update):
        return
    try:
        data = await api_request("GET", "/health")
        await update.effective_message.reply_text(
            "🟢 SMART CHAT API STATUS\n\n"
            f"Status: {data.get('status', 'unknown')}\n"
            f"Service: {data.get('service', 'SMART-CHAT-API')}\n"
            f"Model: {data.get('model', 'not reported')}\n"
            f"Gemini configured: {data.get('gemini_configured', 'unknown')}"
        )
    except httpx.HTTPError:
        await update.effective_message.reply_text("🔴 SMART-CHAT-API status check failed.")


async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not query:
        return
    await query.answer()
    if not await private_owner(update):
        return
    action = query.data or ""
    if action.startswith("generate:"):
        label = action.split(":", 1)[1]
        try:
            data = await api_request("POST", "/admin/keys", json={"label": label})
            key = data.get("api_key")
            if not key:
                await query.message.reply_text("❌ API ne key return nahi ki.")
                return
            await query.message.reply_text(
                "✅ Nayi SMART API Key ban gayi!\n\n"
                f"Label: {data.get('label', label)}\n"
                f"API Key:\n{key}\n\n"
                "⚠️ Ise private jagah save karein. Ye key dobara nahi dikhai jayegi."
            )
        except httpx.HTTPError:
            await query.message.reply_text("❌ Key generate nahi hui. API status aur Admin Token check karein.")
    elif action == "mykeys":
        await mykeys(update, context)
    elif action == "delete_help":
        await query.message.reply_text("🔴 Key delete karne ke liye /mykeys se ID dekhein, phir /delete KEY_ID bhejein.")
    elif action == "status":
        await status_command(update, context)


def main():
    missing = [
        name for name, value in (
            ("TELEGRAM_BOT_TOKEN", BOT_TOKEN),
            ("TELEGRAM_OWNER_ID", OWNER_ID),
            ("SMART_ADMIN_TOKEN", ADMIN_TOKEN),
        ) if not value
    ]
    if missing:
        raise RuntimeError("Missing required environment variables: " + ", ".join(missing))
    if not OWNER_ID.isdigit():
        raise RuntimeError("TELEGRAM_OWNER_ID must be your numeric Telegram user ID")
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("generate", generate))
    app.add_handler(CommandHandler("mykeys", mykeys))
    app.add_handler(CommandHandler("delete", delete))
    app.add_handler(CommandHandler("status", status_command))
    app.add_handler(CallbackQueryHandler(menu_callback))
    log.info("SMART API Key Manager polling started")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
