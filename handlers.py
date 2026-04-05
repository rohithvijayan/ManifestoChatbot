import re

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatAction, ParseMode
from telegram.ext import ContextTypes

from api_client import ask_manifesto
from config import START_IMAGE
from formatter import _escape, format_response

# In-memory language preference per user; default Malayalam
user_languages: dict[int, str] = {}

# ── Edit your start message here ──────────────────────────────────────────────
# {name} is replaced at runtime with the user's first name (MarkdownV2-escaped)
START_MESSAGE = (
    "🔴 *എൽ\.ഡി\.എഫ് മാനിഫെസ്റ്റോ ചാറ്റ്ബോട്ട്*\n"
    "━━━━━━━━━━━━━━━━━━━━\n\n"
    "നമസ്കാരം, *{name}*\! LDF 2026 തെരഞ്ഞെടുപ്പ് മാനിഫെസ്റ്റോയെ കുറിച്ച് "
    "എന്തു ചോദ്യവും ചോദിക്കാം\.\n\n"
    "🌐 /language — ഭാഷ മാറ്റുക\n"
    "❓ /help — സഹായം"
)
# ─────────────────────────────────────────────────────────────────────────────

LANGUAGE_KEYBOARD = InlineKeyboardMarkup([
    [
        InlineKeyboardButton("🇮🇳 മലയാളം", callback_data="lang_ML"),
        InlineKeyboardButton("🇬🇧 English",  callback_data="lang_EN"),
    ]
])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    # Use first_name; fall back to username, then "Friend" if neither exists
    raw_name = user.first_name or user.username or "Friend"
    name = _escape(raw_name)
    message = START_MESSAGE.replace("{name}", name)

    if START_IMAGE:
        await update.message.reply_photo(
            photo=START_IMAGE,
            caption=message,
            parse_mode=ParseMode.MARKDOWN_V2,
        )
    else:
        await update.message.reply_text(message, parse_mode=ParseMode.MARKDOWN_V2)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = user_languages.get(update.effective_user.id, "ML")
    current = "മലയാളം" if lang == "ML" else "English"
    await update.message.reply_text(
        f"LDF 2026 മാനിഫെസ്റ്റോയെ കുറിച്ച് ഏത് ചോദ്യവും ചോദിക്കാം.\n\n"
        f"നിലവിലെ ഭാഷ: {current}\n\n"
        "🌐 /language — ഭാഷ മാറ്റുക\n"
        "❓ /help — സഹായം"
    )


async def language_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "ഭാഷ തിരഞ്ഞെടുക്കുക / Choose language:",
        reply_markup=LANGUAGE_KEYBOARD,
    )


async def language_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    lang = "ML" if query.data == "lang_ML" else "EN"
    user_languages[query.from_user.id] = lang
    label = "🇮🇳 മലയാളം" if lang == "ML" else "🇬🇧 English"
    await query.edit_message_text(f"ഭാഷ മാറ്റി: {label}")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    lang = user_languages.get(user_id, "ML")
    question = update.message.text.strip()

    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id, action=ChatAction.TYPING
    )

    raw = await ask_manifesto(question, lang)
    answer = format_response(raw) if raw else "Sorry, I couldn't get a response. Please try again."

    try:
        await update.message.reply_text(answer, parse_mode=ParseMode.MARKDOWN_V2)
    except Exception:
        # MarkdownV2 parse failed — strip formatting and send plain text
        plain = re.sub(r"\\(.)", r"\1", answer)
        plain = re.sub(r"[*_~`]", "", plain)
        await update.message.reply_text(plain)
