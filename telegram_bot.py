import html
import json
import logging
import os
from pathlib import Path

import httpx
from telegram import CopyTextButton, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatType, ParseMode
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
ADMIN_STORE_PATH = Path(os.getenv("ADMIN_STORE_PATH", "/app/data/smart_chat_admins.json"))


def load_admin_ids() -> set[str]:
    try:
        data = json.loads(ADMIN_STORE_PATH.read_text(encoding="utf-8"))
        return {str(x) for x in data if str(x).isdigit()} if isinstance(data, list) else set()
    except FileNotFoundError:
        return set()
    except (OSError, json.JSONDecodeError):
        log.exception("Could not read admin store")
        return set()


def save_admin_ids(admin_ids: set[str]) -> None:
    ADMIN_STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    temp_path = ADMIN_STORE_PATH.with_suffix(".tmp")
    temp_path.write_text(json.dumps(sorted(admin_ids), indent=2), encoding="utf-8")
    temp_path.replace(ADMIN_STORE_PATH)


def is_admin(update: Update) -> bool:
    user = update.effective_user
    return bool(user and (is_owner(update) or str(user.id) in load_admin_ids()))


def is_owner(update: Update) -> bool:
    user = update.effective_user
    return bool(user and OWNER_ID.isdigit() and str(user.id) == OWNER_ID)


async def private_chat(update: Update) -> bool:
    if not update.effective_chat or update.effective_chat.type != ChatType.PRIVATE:
        if update.effective_message:
            await update.effective_message.reply_text("Security ke liye bot ko private chat mein use karein.")
        return False
    return True


async def private_admin(update: Update) -> bool:
    if not await private_chat(update):
        return False
    if not is_admin(update):
        if update.effective_message:
            await update.effective_message.reply_text("⛔ Access denied. Ye feature sirf Owner/Admin ke liye hai.")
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
    if not await private_chat(update):
        return
    keyboard = [
        [InlineKeyboardButton("💬 Generate Chat Key", callback_data="generate:chat", style="success")],
        [
            InlineKeyboardButton("🔑 My Keys", callback_data="mykeys", style="primary"),
            InlineKeyboardButton("📡 API Status", callback_data="status", style="success"),
        ],
        [InlineKeyboardButton("🗑️ Delete a Key", callback_data="delete_help", style="danger")],
        [InlineKeyboardButton("⚡ POWERED BY SMART BOY", url="https://t.me/SMART_OPll", style="success")],
        [InlineKeyboardButton("👑 OWNER @SMART_OPll", url="https://t.me/SMART_OPll", style="primary")],
        [InlineKeyboardButton("💬 SUPPORT GROUP", url="https://t.me/SMART_MUSIC_SUPPORT", style="success")],
        [InlineKeyboardButton("📢 OFFICIAL CHANNEL", url="https://t.me/GIRLS_BOYS_DP_STYLISH", style="primary")],
    ]
    if is_owner(update):
        keyboard.insert(3, [InlineKeyboardButton("👑 Admin Management", callback_data="admin_menu", style="primary")])
    welcome = (
        "╭━━━〔 <b>SMART CHAT API</b> 〕━━━╮\n"
        "   <b>🔐 PREMIUM KEY MANAGER</b>\n"
        "╰━━━━━━━━━━━━━━━━━━━━━━━━━━╯\n\n"
        "✨ <i>Your private Chat API key command center</i>\n"
        "⚡ <b>SECURE • FAST • RELIABLE</b>\n\n"
        "┌ <b>KEY MANAGEMENT</b>\n"
        "├ 💬 Generate Chat API Key\n"
        "├ 🔑 View your generated keys\n"
        "├ 📡 Check live API status\n"
        "└ 🗑️ Revoke a key anytime\n\n"
        "┌ <b>QUICK COMMANDS</b>\n"
        "├ <code>/generate</code> — Create a key\n"
        "├ <code>/mykeys</code> — View your keys\n"
        "├ <code>/delete KEY_ID</code> — Revoke a key\n"
        "└ <code>/status</code> — Check API health\n\n"
        "👑 <b>OWNER:</b> @SMART_OPll\n"
        "<i>Choose an option below to continue.</i>"
    )
    await update.effective_message.reply_text(
        welcome,
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.HTML,
        disable_web_page_preview=True,
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await start(update, context)


async def generate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await private_admin(update):
        return
    label = "smart-chat"
    if context.args:
        label = " ".join(context.args)[:64].strip()
    try:
        data = await api_request("POST", "/admin/keys", json={"label": label})
        key = data.get("api_key")
        if not key:
            await update.effective_message.reply_text("❌ API ne key return nahi ki. Railway logs check karein.")
            return
        safe_key = html.escape(str(key))
        copy_keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("📋 COPY API KEY", copy_text=CopyTextButton(text=str(key)))
        ]])
        await update.effective_message.reply_text(
            "✅ <b>SMART CHAT API KEY CREATED</b>\n"
            f"🆔 <b>Key ID:</b> {html.escape(str(data.get('id', 'N/A')))}\n"
            f"🏷️ <b>Label:</b> {html.escape(str(data.get('label', label)))}\n\n"
            "🔑 <b>YOUR API KEY</b>\n"
            f"<code>{safe_key}</code>\n\n"
            "👇 <b>Tap the button below to copy your key.</b>\n"
            "⚠️ <b>Keep this key private.</b> It is shown only once.",
            parse_mode=ParseMode.HTML,
            reply_markup=copy_keyboard,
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
            await update.effective_message.reply_text("Abhi koi Chat API key nahi bani hai.")
            return
        lines = ["🔑 SMART CHAT API KEYS (full keys yahan nahi dikhengi):"]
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
    if not await private_chat(update):
        return
    action = query.data or ""
    if action in {"generate:chat", "mykeys", "delete_help"} and not is_admin(update):
        return await query.message.reply_text("⛔ Ye option sirf bot owner ke liye hai.")
    if action == "generate:chat":
        label = "smart-chat"
        try:
            data = await api_request("POST", "/admin/keys", json={"label": label})
            key = data.get("api_key")
            if not key:
                await query.message.reply_text("❌ API ne key return nahi ki.")
                return
            safe_key = html.escape(str(key))
            copy_keyboard = InlineKeyboardMarkup([[
                InlineKeyboardButton("📋 COPY API KEY", copy_text=CopyTextButton(text=str(key)))
            ]])
            await query.message.reply_text(
                "✅ <b>SMART CHAT API KEY CREATED</b>\n"
            f"🆔 <b>Key ID:</b> {html.escape(str(data.get('id', 'N/A')))}\n"
            f"🏷️ <b>Label:</b> {html.escape(str(data.get('label', label)))}\n\n"
            "🔑 <b>YOUR API KEY</b>\n"
            f"<code>{safe_key}</code>\n\n"
            "👇 <b>Tap the button below to copy your key.</b>\n"
            "⚠️ <b>Keep this key private.</b> It is shown only once.",
                parse_mode=ParseMode.HTML,
                reply_markup=copy_keyboard,
            )
        except httpx.HTTPError:
            await query.message.reply_text("❌ Key generate nahi hui. API status aur Admin Token check karein.")
    elif action == "mykeys":
        await mykeys(update, context)
    elif action == "delete_help":
        await query.message.reply_text("🔴 Key delete karne ke liye /mykeys se ID dekhein, phir /delete KEY_ID bhejein.")
    elif action == "status":
        await status_command(update, context)
    elif action == "admin_menu":
        if not is_owner(update):
            return await query.message.reply_text("⛔ Sirf Owner admin manage kar sakta hai.")
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("➕ Add Admin", callback_data="admin_add_help", style="success")],
            [InlineKeyboardButton("➖ Remove Admin", callback_data="admin_remove_help", style="danger")],
            [InlineKeyboardButton("👥 Admin List", callback_data="admin_list", style="primary")],
        ])
        await query.message.reply_text("👑 <b>SMART CHAT ADMIN PANEL</b>\n\nAdmin ko API key generate/manage karne ki permission milegi. Admin kisi aur ko Admin nahi bana sakta.\n\n/addadmin USER_ID\n/removeadmin USER_ID\n/admins", parse_mode=ParseMode.HTML, reply_markup=keyboard)
    elif action == "admin_add_help":
        if is_owner(update):
            await query.message.reply_text("➕ Admin banane ke liye bhejein: /addadmin 123456789")
    elif action == "admin_remove_help":
        if is_owner(update):
            await query.message.reply_text("➖ Admin hatane ke liye bhejein: /removeadmin 123456789")
    elif action == "admin_list":
        if is_owner(update):
            ids = sorted(load_admin_ids())
            await query.message.reply_text("👥 Extra Admins:\n" + ("\n".join(ids) if ids else "Abhi koi extra Admin nahi hai."))



async def addadmin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await private_owner(update):
        return
    if len(context.args) != 1 or not context.args[0].isdigit():
        await update.effective_message.reply_text("Use: /addadmin USER_ID")
        return
    user_id = context.args[0]
    if user_id == OWNER_ID:
        await update.effective_message.reply_text("Owner ko alag se Admin banane ki zaroorat nahi hai.")
        return
    ids = load_admin_ids()
    if user_id in ids:
        await update.effective_message.reply_text("Ye user pehle se Admin hai.")
        return
    ids.add(user_id)
    try:
        save_admin_ids(ids)
        await update.effective_message.reply_text(f"✅ User ID {user_id} ko Admin bana diya. Woh API keys manage kar sakta hai, lekin Admins manage nahi kar sakta.")
    except OSError:
        log.exception("Could not save admin list")
        await update.effective_message.reply_text("❌ Admin save nahi hua. Railway volume/path check karein.")


async def removeadmin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await private_owner(update):
        return
    if len(context.args) != 1 or not context.args[0].isdigit():
        await update.effective_message.reply_text("Use: /removeadmin USER_ID")
        return
    user_id = context.args[0]
    ids = load_admin_ids()
    if user_id not in ids:
        await update.effective_message.reply_text("Ye user Admin list mein nahi mila.")
        return
    ids.remove(user_id)
    try:
        save_admin_ids(ids)
        await update.effective_message.reply_text(f"✅ User ID {user_id} se Admin access hata diya.")
    except OSError:
        log.exception("Could not save admin list")
        await update.effective_message.reply_text("❌ Admin update nahi hua. Railway volume/path check karein.")


async def admins(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await private_owner(update):
        return
    ids = sorted(load_admin_ids())
    await update.effective_message.reply_text("👑 Owner: " + OWNER_ID + "\n👥 Extra Admins:\n" + ("\n".join(ids) if ids else "Abhi koi extra Admin nahi hai."))


async def post_init(app: Application):
    # Telegram's command menu gives users tappable commands, including /start.
    await app.bot.set_my_commands([
        ("start", "Open SMART CHAT API menu"),
        ("generate", "Generate a Chat API key"),
        ("mykeys", "View your API keys"),
        ("delete", "Delete a key by ID"),
        ("status", "Check API status"),
        ("addadmin", "Owner: add an admin"),
        ("removeadmin", "Owner: remove an admin"),
        ("admins", "Owner: list admins"),
        ("help", "Show help and menu"),
    ])
    log.info("Telegram command menu configured")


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
    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("generate", generate))
    app.add_handler(CommandHandler("mykeys", mykeys))
    app.add_handler(CommandHandler("delete", delete))
    app.add_handler(CommandHandler("status", status_command))
    app.add_handler(CommandHandler("addadmin", addadmin))
    app.add_handler(CommandHandler("removeadmin", removeadmin))
    app.add_handler(CommandHandler("admins", admins))
    app.add_handler(CallbackQueryHandler(menu_callback))
    log.info("SMART CHAT API Key Manager polling started")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
