"""Logging configuration and utilities."""

import json
import logging
import sys
from datetime import datetime
from typing import Any

from src.config import settings


class JsonFormatter(logging.Formatter):
    """JSON log formatter."""

    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON.

        Args:
            record: Log record to format.

        Returns:
            JSON formatted log string.
        """
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }

        # Add exception info if present
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        # Add extra fields if present
        if hasattr(record, "extra_data"):
            log_data.update(record.extra_data)

        return json.dumps(log_data, ensure_ascii=False)


class TextFormatter(logging.Formatter):
    """Human-readable text log formatter."""

    def __init__(self):
        """Initialize text formatter with standard format."""
        fmt = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        super().__init__(fmt=fmt, datefmt="%Y-%m-%d %H:%M:%S")


def setup_logging() -> None:
    """Configure logging based on settings.

    Creates log directory if it doesn't exist and sets up both
    file and console handlers with appropriate formatters.
    """
    # Create log directory
    log_path = settings.get_log_file_path()
    log_path.parent.mkdir(parents=True, exist_ok=True)

    # Get root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(settings.log_level)

    # Remove existing handlers to avoid duplicates
    root_logger.handlers.clear()

    # Choose formatter based on settings
    if settings.log_format == "json":
        formatter = JsonFormatter()
    else:
        formatter = TextFormatter()

    # File handler
    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setLevel(settings.log_level)
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)

    # Console handler (always use text format for readability)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(settings.log_level)
    console_handler.setFormatter(TextFormatter())
    root_logger.addHandler(console_handler)

    # Set log levels for third-party libraries
    logging.getLogger("slack_sdk").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance with the given name.

    Args:
        name: Name of the logger (typically __name__).

    Returns:
        Configured logger instance.
    """
    return logging.getLogger(name)


def log_with_context(
    logger: logging.Logger,
    level: int,
    message: str,
    **context: Any,
) -> None:
    """Log a message with additional context data.

    Args:
        logger: Logger instance to use.
        level: Logging level (e.g., logging.INFO).
        message: Log message.
        **context: Additional context data to include in log.
    """
    if settings.log_format == "json":
        # For JSON logs, add context as extra data
        extra = {"extra_data": context}
        logger.log(level, message, extra=extra)
    else:
        # For text logs, append context to message
        if context:
            context_str = ", ".join(f"{k}={v}" for k, v in context.items())
            message = f"{message} [{context_str}]"
        logger.log(level, message)


def mask_sensitive_data(text: str) -> str:
    """Mask sensitive information in text for logging.

    Args:
        text: Text that may contain sensitive information.

    Returns:
        Text with sensitive data masked.
    """
    import re

    # Mask email addresses
    text = re.sub(r"[\w\.-]+@[\w\.-]+\.\w+", "***@***.***", text)

    # Mask phone numbers (various formats)
    text = re.sub(r"\b\d{3}[-.]?\d{3,4}[-.]?\d{4}\b", "***-***-****", text)

    # Mask Slack tokens (if accidentally logged)
    text = re.sub(r"xox[baprs]-[0-9a-zA-Z-]+", "xox*-***", text)

    # Mask credit card numbers
    text = re.sub(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b", "****-****-****-****", text)

    return text
