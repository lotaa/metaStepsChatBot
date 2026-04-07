"""
bot/handlers.py
───────────────
All Telegram command and message handlers.

Flow for each user message
    1. Show a "Thinking…" status message right away (good UX).
    2. Send TYPING chat action to show the bot is active.
    3. Await the agent (runs in a thread so the event loop is free).
    4. Replace / delete the status message with the real answer.
    5. Split the answer into ≤4000-char chunks if needed (Telegram limit).
    6. Try to render with Markdown; fall back to plain text on parse errors.
"""
from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING

from telegram import Update
from telegram.constants import ChatAction, ParseMode
from telegram.error import BadRequest
from telegram.ext import ContextTypes

if TYPE_CHECKING:
    from agent.agent import ArtStudyAgent

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

MAX_CHUNK = 4000  # Telegram hard limit is 4096; we use 4000 for safety margin


def _split_text(text: str, max_len: int = MAX_CHUNK) -> list[str]:
    """Split *text* into chunks ≤ max_len, breaking on newlines where possible."""
    if len(text) <= max_len:
        return [text]

    chunks: list[str] = []
    while text:
        if len(text) <= max_len:
            chunks.append(text)
            break
        split_at = text.rfind("\n", 0, max_len)
        split_at = split_at if split_at > 0 else max_len
        chunks.append(text[:split_at])
        text = text[split_at:].lstrip("\n")
    return chunks


async def _safe_reply(update: Update, text: str) -> None:
    """Send *text* to the user, trying Markdown first then plain text."""
    chunks = _split_text(text)
    total = len(chunks)
    for i, chunk in enumerate(chunks):
        prefix = f"*Part {i + 1}/{total}*\n\n" if total > 1 else ""
        payload = prefix + chunk
        try:
            await update.message.reply_text(payload, parse_mode=ParseMode.MARKDOWN)
        except BadRequest:
            # Markdown parse error — strip any prefix asterisks and resend
            safe_payload = re.sub(r"\*Part \d+/\d+\*\n\n", "", payload)
            await update.message.reply_text(safe_payload)


# ─────────────────────────────────────────────────────────────────────────────
# /start
# ─────────────────────────────────────────────────────────────────────────────

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    text = context.bot_data.get(
        "bot_start_text",
        "🎨 *Welcome, {first_name}!*\n\nI'm your ArtStudy AI assistant.",
    ).replace("{first_name}", user.first_name)
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


# ─────────────────────────────────────────────────────────────────────────────
# /help
# ─────────────────────────────────────────────────────────────────────────────

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = context.bot_data.get(
        "bot_help_text",
        "🆘 *Help*\n\nSend me a question and I'll search for the best answer!",
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


# ─────────────────────────────────────────────────────────────────────────────
# /about
# ─────────────────────────────────────────────────────────────────────────────

async def about_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = context.bot_data.get(
        "bot_about_text",
        "ℹ️ *About*\n\nPowered by AWS Bedrock, LangChain, and DuckDuckGo search.",
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


# ─────────────────────────────────────────────────────────────────────────────
# /clear
# ─────────────────────────────────────────────────────────────────────────────

async def clear_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    agent: ArtStudyAgent | None = context.bot_data.get("agent")
    if agent:
        agent.clear_history(str(update.effective_chat.id))
    await update.message.reply_text(
        "🗑️ Conversation history cleared!\n"
        "Ask me anything to start a fresh session. 🎨",
    )


# ─────────────────────────────────────────────────────────────────────────────
# Main message handler
# ─────────────────────────────────────────────────────────────────────────────

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Process a student's text message through the ArtStudy agent."""
    agent: ArtStudyAgent | None = context.bot_data.get("agent")
    if not agent:
        await update.message.reply_text(
            "❌ The AI agent is not ready yet. Please try again in a moment."
        )
        return

    user_text = update.message.text.strip()
    if not user_text:
        return

    session_id = str(update.effective_chat.id)
    logger.info(
        "chat_id=%s user_id=%s message=%.120s",
        session_id,
        update.effective_user.id,
        user_text,
    )

    # Immediately send a per-bot "thinking" placeholder so the user isn't left waiting
    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id, action=ChatAction.TYPING
    )
    thinking_text = context.bot_data.get(
        "bot_thinking_text",
        "🤔 *Thinking deeply…*\n_Searching for the best answer — this takes a few seconds…_",
    )
    thinking_msg = await update.message.reply_text(
        thinking_text,
        parse_mode=ParseMode.MARKDOWN,
    )

    try:
        answer = await agent.ask(session_id, user_text)

        # Remove the placeholder before sending the real answer
        try:
            await thinking_msg.delete()
        except BadRequest:
            pass  # Already deleted or too old — not a problem

        if not answer:
            await update.message.reply_text(
                "⚠️ I couldn't generate a response. Please rephrase your question."
            )
            return

        await _safe_reply(update, answer)

    except Exception as exc:
        logger.error("handle_message error: %s", exc, exc_info=True)
        try:
            await thinking_msg.delete()
        except BadRequest:
            pass

        exc_str = str(exc).lower()
        if "ratelimit" in exc_str or "202" in exc_str or "rate limit" in exc_str:
            user_msg = (
                "⏳ *Search is temporarily busy.*\n"
                "DuckDuckGo is rate-limiting requests right now.\n"
                "Please wait **10–20 seconds** and try again.\n\n"
                "💡 _Tip: Add a Tavily API key to `.env` to eliminate this issue entirely._"
            )
        else:
            user_msg = (
                "❌ I ran into an error while answering your question.\n"
                "Please try again in a moment, or /clear and restart the session.\n\n"
                f"_Details: {str(exc)[:120]}_"
            )
        await update.message.reply_text(user_msg, parse_mode=ParseMode.MARKDOWN)


# ─────────────────────────────────────────────────────────────────────────────
# Global error handler
# ─────────────────────────────────────────────────────────────────────────────

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Log unhandled exceptions and notify the user if possible."""
    logger.error("Unhandled exception: %s", context.error, exc_info=context.error)
    if isinstance(update, Update) and update.message:
        await update.message.reply_text(
            "❌ An unexpected error occurred. Please try again later."
        )
