"""
bot/bot.py
──────────
Assembles three independent Telegram Applications — one per agent — and
runs them concurrently inside a single asyncio event loop.

Bot 1 — Web Search Bot   (TELEGRAM_BOT_TOKEN)
    Searches broadly and returns synthesised answers with cited sources.

Bot 2 — Tutorial Bot     (TELEGRAM_BOT_TOKEN_2)
    Finds real step-by-step tutorials and how-to guides.

Bot 3 — Links Bot        (TELEGRAM_BOT_TOKEN_3)
    Returns a clean bullet list of relevant URLs — no synthesis.
"""
from __future__ import annotations

import asyncio
import contextlib
import logging

from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
)

from config import Config
from bot.handlers import (
    about_command,
    clear_command,
    error_handler,
    handle_message,
    help_command,
    start_command,
)

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Internal helper — build one fully configured Application
# ─────────────────────────────────────────────────────────────────────────────

def _create_application(
    token: str,
    agent,
    *,
    bot_label: str,
    bot_start_text: str,
    bot_about_text: str,
    bot_help_text: str,
    bot_thinking_text: str,
) -> Application:
    """Build a Telegram Application for one bot, injecting its identity via bot_data."""
    app = Application.builder().token(token).build()

    # Bot identity stored in bot_data so all handlers can read it without globals
    app.bot_data["agent"] = agent
    app.bot_data["bot_label"] = bot_label
    app.bot_data["bot_start_text"] = bot_start_text
    app.bot_data["bot_about_text"] = bot_about_text
    app.bot_data["bot_help_text"] = bot_help_text
    app.bot_data["bot_thinking_text"] = bot_thinking_text

    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help",  help_command))
    app.add_handler(CommandHandler("clear", clear_command))
    app.add_handler(CommandHandler("about", about_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_error_handler(error_handler)

    logger.info("Configured Telegram Application: %s", bot_label)
    return app


# ─────────────────────────────────────────────────────────────────────────────
# Factory — Bot 1: Web Search Agent
# ─────────────────────────────────────────────────────────────────────────────

def create_web_search_application(config: Config) -> Application:
    """Build the Web Search Bot application (TELEGRAM_BOT_TOKEN)."""
    from agent.web_search_agent import create_web_search_agent

    logger.info("Initialising Web Search Agent…")
    agent = create_web_search_agent(config)

    start_text = (
        "🌐 *Welcome to the Web Search Bot, {first_name}!*\n\n"
        "I search the internet broadly and return *comprehensive, synthesised answers* "
        "with cited sources.\n\n"
        "*What I do best:*\n"
        "📖  Art history, movements, and famous artists\n"
        "🎨  Art theory — colour, composition, aesthetics\n"
        "ℹ️   MetaSteps platform features and information\n"
        "🏫  General academic and research questions\n\n"
        "*Commands:*\n"
        "/start — Show this message\n"
        "/help  — Example questions\n"
        "/clear — Wipe conversation history\n"
        "/about — About this bot\n\n"
        "_Just ask your question and I'll search and synthesise the best answer!_"
    )
    about_text = (
        "ℹ️ *Web Search Bot*\n\n"
        "Searches the internet and Wikipedia broadly, then synthesises a "
        "comprehensive, well-cited answer.\n\n"
        "*Powered by:*\n"
        "• AWS Bedrock (Claude LLM)\n"
        "• DuckDuckGo live web search\n"
        "• Wikipedia\n"
        "• LangChain agent framework\n\n"
        "Use this bot for factual questions, art history, theory, and research.\n"
        "_For step-by-step guides use the Tutorial Bot._\n"
        "_For a list of links use the Links Bot._"
    )
    help_text = (
        "🆘 *Web Search Bot — Example Questions*\n\n"
        "*Art History & Theory*\n"
        "• `What is Impressionism and who were its key artists?`\n"
        "• `Explain the colour wheel and complementary colours`\n"
        "• `Who was Frida Kahlo and why is she significant?`\n\n"
        "*MetaSteps Platform*\n"
        "• `What features does MetaSteps offer for virtual exhibitions?`\n"
        "• `What is MetaSteps.com and who is it for?`\n\n"
        "*General Research*\n"
        "• `What is the difference between Abstract and Conceptual art?`\n"
        "• `What should I include in an artist statement?`\n\n"
        "💡 *Tip:* Use the Tutorial Bot for _how-to_ questions, and the "
        "Links Bot when you just want a list of resources."
    )

    return _create_application(
        config.TELEGRAM_BOT_TOKEN,
        agent,
        bot_label="🌐 Web Search Bot",
        bot_start_text=start_text,
        bot_about_text=about_text,
        bot_help_text=help_text,
        bot_thinking_text="🌐 *Searching… | جاري البحث…*\n_Researching your question | جاري البحث عن إجابتك…_",
    )


# ─────────────────────────────────────────────────────────────────────────────
# Factory — Bot 2: Tutorial Agent
# ─────────────────────────────────────────────────────────────────────────────

def create_tutorial_application(config: Config) -> Application:
    """Build the Tutorial Bot application (TELEGRAM_BOT_TOKEN_2)."""
    from agent.tutorial_agent import create_tutorial_agent

    logger.info("Initialising Tutorial Agent…")
    agent = create_tutorial_agent(config)

    start_text = (
        "📚 *Welcome to the Tutorial Bot, {first_name}!*\n\n"
        "I specialise in finding *step-by-step tutorials and how-to guides* "
        "for art techniques and the MetaSteps platform.\n\n"
        "*What I do best:*\n"
        "🖌  Painting, drawing, and sculpture techniques\n"
        "💻  Digital art and photo editing guides\n"
        "🏛  MetaSteps — uploading art, creating exhibitions\n"
        "🎓  Any skill you want to learn step by step\n\n"
        "*Commands:*\n"
        "/start — Show this message\n"
        "/help  — Example questions\n"
        "/clear — Wipe conversation history\n"
        "/about — About this bot\n\n"
        "_Ask me anything you want to learn HOW TO DO!_"
    )
    about_text = (
        "ℹ️ *Tutorial Bot*\n\n"
        "Finds real step-by-step tutorials from the internet and presents "
        "them as clear, numbered instructions with source links.\n\n"
        "*Powered by:*\n"
        "• AWS Bedrock (Claude LLM)\n"
        "• DuckDuckGo tutorial search\n"
        "• MetaSteps-specific search\n"
        "• LangChain agent framework\n\n"
        "Use this bot when you want to learn *how to do* something.\n"
        "_For background research use the Web Search Bot._\n"
        "_For a list of links use the Links Bot._"
    )
    help_text = (
        "🆘 *Tutorial Bot — Example Questions*\n\n"
        "*Art Techniques*\n"
        "• `How do I paint a watercolour wash step by step?`\n"
        "• `Tutorial for blending colours in digital art`\n"
        "• `How do I draw realistic eyes for beginners?`\n\n"
        "*MetaSteps Platform*\n"
        "• `How do I upload a 3-D object to MetaSteps?`\n"
        "• `Step-by-step guide to creating a MetaSteps exhibition`\n"
        "• `How do I share my MetaSteps gallery with my teacher?`\n\n"
        "*Study & Portfolio*\n"
        "• `How do I build an art portfolio step by step?`\n"
        "• `How do I write an artist statement?`\n\n"
        "💡 *Tip:* Start your question with _\"How do I…\"_ or "
        "_\"Step-by-step guide to…\"_ for best results."
    )

    return _create_application(
        config.TELEGRAM_BOT_TOKEN_2,
        agent,
        bot_label="📚 Tutorial Bot",
        bot_start_text=start_text,
        bot_about_text=about_text,
        bot_help_text=help_text,
        bot_thinking_text="📚 *Finding tutorials… | جاري البحث عن دروس…*\n_Searching for guides | جاري العثور على الأدلة…_",
    )


# ─────────────────────────────────────────────────────────────────────────────
# Factory — Bot 3: Links Agent
# ─────────────────────────────────────────────────────────────────────────────

def create_links_application(config: Config) -> Application:
    """Build the Links Bot application (TELEGRAM_BOT_TOKEN_3)."""
    from agent.links_agent import create_links_agent

    logger.info("Initialising Links Agent…")
    agent = create_links_agent(config)

    start_text = (
        "🔗 *Welcome to the Links Bot, {first_name}!*\n"
        "🔗 *مرحباً بك في بوت الروابط، {first_name}!*\n\n"
        "I search the internet and return a *clean list of relevant URLs* — "
        "art tutorials, MetaSteps, history, tools, and more.\n"
        "أبحث في الإنترنت وأعود بقائمة روابط مفيدة حول الفن، MetaSteps، والمزيد.\n\n"
        "*Commands / الأوامر:*\n"
        "/start — Show this message | عرض هذه الرسالة\n"
        "/help  — Examples | أمثلة\n"
        "/clear — Clear history | مسح المحادثة\n"
        "/about — About | عن البوت\n\n"
        "_Just tell me what topic you want links for! | فقط أخبرني الموضوع!_"
    )
    about_text = (
        "ℹ️ *Links Bot*\n\n"
        "Searches the internet and returns a curated bullet list of relevant "
        "URLs — no essays, no synthesis, just direct links.\n"
        "يبحث في الإنترنت ويعيد قائمة روابط منظمة — بدون مقالات، فقط روابط مباشرة.\n\n"
        "*Powered by:*\n"
        "• AWS Bedrock (Claude LLM)\n"
        "• DuckDuckGo structured results search\n"
        "• LangChain agent framework\n\n"
        "_For full explanations use the Web Search Bot._\n"
        "_For step-by-step guides use the Tutorial Bot._"
    )
    help_text = (
        "🆘 *Links Bot — Examples | أمثلة*\n\n"
        "*English:*\n"
        "• `Find links about oil painting techniques`\n"
        "• `Resources for learning digital illustration`\n"
        "• `Links about MetaSteps virtual exhibition platform`\n\n"
        "*عربي:*\n"
        "• `روابط عن تقنيات الرسم بالزيت`\n"
        "• `مصادر لتعلم الرسم الرقمي`\n"
        "• `روابط عن منصة MetaSteps`\n\n"
        "💡 Be specific for better results | كن محدداً للحصول على نتائج أفضل."
    )

    return _create_application(
        config.TELEGRAM_BOT_TOKEN_3,
        agent,
        bot_label="🔗 Links Bot",
        bot_start_text=start_text,
        bot_about_text=about_text,
        bot_help_text=help_text,
        bot_thinking_text="🔗 *Searching… | جاري البحث…*\n_Finding the best links | جاري إيجاد أفضل الروابط…_",
    )


# ─────────────────────────────────────────────────────────────────────────────
# Async runner — starts all three bots concurrently in one event loop
# ─────────────────────────────────────────────────────────────────────────────

async def _run_async(apps: list[Application]) -> None:
    """Initialise, start, and run all apps until interrupted."""
    async with contextlib.AsyncExitStack() as stack:
        for app in apps:
            await stack.enter_async_context(app)

        for app in apps:
            await app.start()

        for app in apps:
            await app.updater.start_polling(
                drop_pending_updates=True,
                allowed_updates=["message"],
            )

        bot_labels = [app.bot_data.get("bot_label", "?") for app in apps]
        logger.info("🚀 All %d bots running: %s", len(apps), " | ".join(bot_labels))
        logger.info("Press Ctrl+C to stop all bots.")

        try:
            await asyncio.Event().wait()   # block forever until cancelled
        finally:
            for app in reversed(apps):
                if app.updater and app.updater.running:
                    await app.updater.stop()
            for app in reversed(apps):
                if app.running:
                    await app.stop()


def run_all_bots(config: Config) -> None:
    """Build and run all three Telegram bots. Blocks until Ctrl+C."""
    apps = [
        create_web_search_application(config),
        create_tutorial_application(config),
        create_links_application(config),
    ]
    try:
        asyncio.run(_run_async(apps))
    except KeyboardInterrupt:
        logger.info("All bots stopped by user.")
