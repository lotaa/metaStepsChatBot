"""
main.py — application entry point.

Usage:
    python main.py

The process blocks until interrupted (Ctrl+C / SIGTERM).
"""
from __future__ import annotations

import logging
import socket
import sys

# ── Socket lock — only cross-platform (incl. Windows) reliable approach.
# Binding a TCP port succeeds for the first instance and raises OSError for
# every subsequent one — no PID files, no os.kill() Windows quirks.
_LOCK_PORT = 47200           # arbitrary high port; change if already in use
_lock_socket: socket.socket | None = None  # kept alive for the process lifetime


def _acquire_lock() -> None:
    """Bind a local TCP port as a single-instance lock.

    Why sockets instead of PID files:
    - os.kill(pid, 0) raises PermissionError on Windows for *live* processes,
      making it impossible to distinguish 'process alive' from 'process dead'.
    - A bound socket is released automatically by the OS when the process exits
      — no stale lock files to clean up manually.
    """
    global _lock_socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 0)
    try:
        sock.bind(("127.0.0.1", _LOCK_PORT))
    except OSError:
        print(
            f"\n❌  Another bot instance is already running (port {_LOCK_PORT} is taken).\n"
            "   Stop the other instance first (kill the Python process),\n"
            "   then try again.\n",
            file=sys.stderr,
        )
        sys.exit(1)
    _lock_socket = sock  # Keep alive — releasing it would free the port


def setup_logging(level: str = "INFO") -> None:
    """Configure root logger with a clean, timestamped format."""
    numeric = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        format="%(asctime)s | %(levelname)-8s | %(name)s — %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        level=numeric,
        handlers=[logging.StreamHandler(sys.stdout)],
    )
    for noisy_logger in ("httpx", "httpcore", "urllib3", "botocore", "boto3"):
        logging.getLogger(noisy_logger).setLevel(logging.WARNING)


def main() -> None:
    _acquire_lock()  # Exits immediately if another instance is already running

    from config import Config

    config = Config()
    setup_logging(config.LOG_LEVEL)

    logger = logging.getLogger(__name__)
    logger.info("═" * 60)
    logger.info("  ArtStudy AI — Telegram Bot")
    logger.info("═" * 60)

    config.validate()

    logger.info("Bedrock model : %s", config.BEDROCK_MODEL_ID)
    logger.info("AWS region    : %s", config.AWS_REGION)
    logger.info("Max iterations: %d", config.MAX_ITERATIONS)
    logger.info("History window: %d messages", config.MAX_HISTORY_MESSAGES)

    from bot.bot import run_all_bots
    run_all_bots(config)


if __name__ == "__main__":
    main()
