import logging
import traceback

import httpx
from telegram import Update
from telegram.constants import ParseMode
from telegram.error import (
    BadRequest,
    Forbidden,
    NetworkError,
    TelegramError,
    TimedOut,
)
from telegram.ext import ContextTypes

logger = logging.getLogger(__name__)


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Central error handler — log everything, send user-friendly replies."""
    error = context.error

    # ── Log full traceback ───────────────────────────────────────────────────
    logger.error("Exception while handling update:\n%s", traceback.format_exc())

    # Determine a user-facing message based on error type
    user_message = _classify_error(error)

    # Try to reply to the user if the update has a message
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(user_message)
        except Exception:
            pass  # don't let the error handler itself crash the bot


def _classify_error(error: Exception) -> str:
    # ── API / network errors ─────────────────────────────────────────────────
    if isinstance(error, httpx.TimeoutException):
        return (
            "⏱ The manifesto API took too long to respond.\n"
            "Please try again in a moment."
        )

    if isinstance(error, httpx.ConnectError):
        return (
            "🔌 Could not reach the manifesto API.\n"
            "Please try again in a moment."
        )

    if isinstance(error, httpx.HTTPStatusError):
        if error.response.status_code == 422:
            return (
                "Please ask a question about the LDF 2026 manifesto.\n\n"
                "Example: What are LDF's plans for employment?"
            )
        if error.response.status_code == 429:
            return "🚦 The API is receiving too many requests. Please wait a moment and try again."
        if error.response.status_code >= 500:
            return "🛠 The manifesto API is temporarily unavailable. Please try again later."
        return "Something went wrong with the API. Please try again."

    # ── Telegram errors ──────────────────────────────────────────────────────
    if isinstance(error, TimedOut):
        return "⏱ Telegram timed out. Please try sending your message again."

    if isinstance(error, NetworkError):
        return "🔌 A network error occurred. Please check your connection and try again."

    if isinstance(error, Forbidden):
        # Bot was blocked — nothing to reply, just log
        logger.warning("Bot was blocked by user.")
        return None

    if isinstance(error, BadRequest):
        logger.error("Bad Telegram request: %s", error.message)
        return None  # usually a developer error, don't surface to user

    if isinstance(error, TelegramError):
        return "⚠️ A Telegram error occurred. Please try again."

    # ── Catch-all ────────────────────────────────────────────────────────────
    return "Something went wrong. Please try again."
