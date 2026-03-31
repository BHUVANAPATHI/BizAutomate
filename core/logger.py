"""
core/logger.py
━━━━━━━━━━━━━
Centralized logging configuration for BizAutomate.

Features:
- Rotating file handler (daily, 30-day retention)
- Color-coded console output
- Structured log format with timestamps
- Per-module named loggers
- Performance timing decorator
"""

import logging
import logging.handlers
import functools
import time
from pathlib import Path
from datetime import datetime


# ── ANSI color codes for console ────────────────────────────────
class _Colors:
    RESET   = "\033[0m"
    RED     = "\033[31m"
    YELLOW  = "\033[33m"
    GREEN   = "\033[32m"
    CYAN    = "\033[36m"
    MAGENTA = "\033[35m"
    GREY    = "\033[90m"


LEVEL_COLORS = {
    "DEBUG":    _Colors.GREY,
    "INFO":     _Colors.GREEN,
    "WARNING":  _Colors.YELLOW,
    "ERROR":    _Colors.RED,
    "CRITICAL": _Colors.MAGENTA,
}


class _ColorFormatter(logging.Formatter):
    """Console formatter with ANSI color support."""

    FMT = "  {color}[{level:<8}]{reset} {grey}{time}{reset}  {msg}"

    def format(self, record: logging.LogRecord) -> str:
        color = LEVEL_COLORS.get(record.levelname, _Colors.RESET)
        return self.FMT.format(
            color=color,
            level=record.levelname,
            reset=_Colors.RESET,
            grey=_Colors.GREY,
            time=datetime.fromtimestamp(record.created).strftime("%H:%M:%S"),
            msg=record.getMessage(),
        )


class _FileFormatter(logging.Formatter):
    """Plain formatter for log files."""

    def format(self, record: logging.LogRecord) -> str:
        ts = datetime.fromtimestamp(record.created).strftime("%Y-%m-%d %H:%M:%S")
        return f"{ts} | {record.levelname:<8} | {record.name:<25} | {record.getMessage()}"


# ── Singleton root logger setup ─────────────────────────────────
_initialized = False

def _setup_root_logger():
    global _initialized
    if _initialized:
        return

    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)

    root = logging.getLogger("bizautomate")
    root.setLevel(logging.DEBUG)

    # Console handler — INFO and above
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(_ColorFormatter())

    # Rotating file handler — DEBUG and above
    file_handler = logging.handlers.TimedRotatingFileHandler(
        filename=log_dir / "bizautomate.log",
        when="midnight",
        backupCount=30,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(_FileFormatter())

    # Error-only file handler
    error_handler = logging.handlers.RotatingFileHandler(
        filename=log_dir / "errors.log",
        maxBytes=5 * 1024 * 1024,  # 5 MB
        backupCount=5,
        encoding="utf-8",
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(_FileFormatter())

    root.addHandler(console_handler)
    root.addHandler(file_handler)
    root.addHandler(error_handler)

    _initialized = True


def get_logger(name: str) -> logging.Logger:
    """
    Return a named logger under the 'bizautomate' hierarchy.

    Args:
        name: Module or component name (e.g., 'file_processor')

    Returns:
        Configured Logger instance
    """
    _setup_root_logger()
    return logging.getLogger(f"bizautomate.{name}")


def log_timing(logger: logging.Logger = None):
    """
    Decorator to measure and log function execution time.

    Usage:
        @log_timing()
        def my_function(): ...
    """
    def decorator(func):
        _logger = logger or get_logger(func.__module__)

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start = time.perf_counter()
            _logger.debug(f"→ {func.__qualname__} started")
            try:
                result = func(*args, **kwargs)
                elapsed = time.perf_counter() - start
                _logger.info(f"✓ {func.__qualname__} completed in {elapsed:.3f}s")
                return result
            except Exception as exc:
                elapsed = time.perf_counter() - start
                _logger.error(f"✗ {func.__qualname__} failed after {elapsed:.3f}s: {exc}")
                raise

        return wrapper
    return decorator
