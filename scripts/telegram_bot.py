#!/usr/bin/env python3
"""
Telegram -> Obsidian daily-note memo bot.

Reads messages sent to your Telegram bot and appends them as timestamped
entries to today's Obsidian daily note, under the section header configured
in config/config.yaml (default `# MEMOS`).

Layout:
- ../config/config.yaml   vault path, daily-note format, allowed user IDs
- ../.env                 bot token (TELEGRAM_BOT_TOKEN)

Run manually:
  python scripts/telegram_bot.py

For unattended operation, see launchd/com.user.memobot.plist.example.
"""
import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, MessageHandler, filters

from memo_utils import load_config, write_memo

# Load .env from repo root (one level up from scripts/).
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(message)s",
    # WARNING (not INFO) on purpose: python-telegram-bot's INFO-level HTTP logs
    # include the full Telegram API URL, which has the bot token in the path.
    # We keep WARNING/ERROR so genuine problems still surface in /tmp/memobot.error.log.
    level=logging.WARNING,
    stream=sys.stderr,
)
logger = logging.getLogger(__name__)


def _is_allowed(user_id: int, allowed: list) -> bool:
    return user_id in allowed


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    config = context.bot_data["config"]
    if not _is_allowed(update.effective_user.id, config["telegram_allowed_users"]):
        return  # silently drop; the bot is private

    text = update.message.text
    try:
        ts = update.message.date.astimezone()  # Telegram timestamps are UTC
        write_memo(text, config, timestamp=ts)
        await update.message.reply_text(f"✓ {ts.strftime('%H:%M')}")
    except Exception:
        logger.exception("Failed to write memo")
        await update.message.reply_text("✗ Failed to write memo. Check logs.")


async def handle_unsupported(update: Update, context: ContextTypes.DEFAULT_TYPE):
    config = context.bot_data["config"]
    if not _is_allowed(update.effective_user.id, config["telegram_allowed_users"]):
        return
    await update.message.reply_text("⚠️ Only text is supported.")


def main():
    config = load_config()

    # Fail-closed: refuse to start without an explicit allowlist. This prevents
    # a fresh clone from accidentally accepting writes from anyone who finds
    # the bot on Telegram.
    allowed = config.get("telegram_allowed_users") or []
    if not allowed:
        print(
            "Error: telegram_allowed_users is empty in config/config.yaml.\n"
            "For safety, this bot refuses to start without an explicit allowlist.\n"
            "Message @userinfobot on Telegram to get your numeric user ID,\n"
            "then add it under telegram_allowed_users in config/config.yaml.",
            file=sys.stderr,
        )
        sys.exit(1)
    config["telegram_allowed_users"] = list(allowed)

    token_env = config.get("telegram_token_env", "TELEGRAM_BOT_TOKEN")
    token = os.environ.get(token_env)
    if not token:
        print(
            f"Error: environment variable '{token_env}' is not set.\n"
            f"Copy .env.example to .env and fill in your bot token, or export\n"
            f"{token_env} in your shell before running.",
            file=sys.stderr,
        )
        sys.exit(1)

    vault = Path(config["vault_path"])
    if not vault.exists():
        print(f"Warning: vault path not found: {vault}", file=sys.stderr)

    app = ApplicationBuilder().token(token).build()
    app.bot_data["config"] = config

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(
        MessageHandler(
            filters.PHOTO
            | filters.Document.ALL
            | filters.Sticker.ALL
            | filters.VOICE
            | filters.AUDIO,
            handle_unsupported,
        )
    )

    print(f"Bot started. Vault: {vault}", flush=True)
    app.run_polling()


if __name__ == "__main__":
    main()
