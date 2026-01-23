"""
Structured logging configuration for SAGE AI Service.
Provides JSON-formatted logs with request ID tracking, context enrichment,
and log aggregation support for production environments.
"""

import contextvars
import json
import logging
import sys
import traceback
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from pydantic import Field
from pydantic_settings import BaseSettings

# Context variable for request ID tracking
request_id_ctx: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "request_id", default=None
)
user_id_ctx: contextvars.ContextVar[str | None] = contextvars.ContextVar("user_id", default=None)
workspace_id_ctx: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "workspace_id", default=None
)


class LoggingSettings(BaseSettings):
    """Logging configuration settings."""

    log_level: str = Field(default="INFO", description="Log level (DEBUG, INFO, WARNING, ERROR)")
    log_format: str = Field(
        default="json",
        description="Log format: 'json' for structured logging, 'text' for human-readable",
    )
    log_to_file: bool = Field(default=False, description="Enable file logging")
    log_file_path: str = Field(default="logs/sage.log", description="Log file path")
    log_max_size_mb: int = Field(default=100, description="Max log file size before rotation")
    log_backup_count: int = Field(default=5, description="Number of backup log files to keep")
    include_traceback: bool = Field(default=True, description="Include full traceback in errors")
    redact_sensitive: bool = Field(default=True, description="Redact sensitive data from logs")

    model_config = {
        "env_prefix": "LOG_",
    }


def get_logging_settings() -> LoggingSettings:
    """Get logging settings from environment."""
    return LoggingSettings()


# Sensitive field patterns to redact
SENSITIVE_PATTERNS = [
    "password",
    "api_key",
    "apikey",
    "secret",
    "token",
    "authorization",
    "bearer",
    "credential",
    "private_key",
]


def redact_sensitive_data(data: dict[str, Any]) -> dict[str, Any]:
    """
    Recursively redact sensitive data from a dictionary.

    Args:
        data: Dictionary to redact

    Returns:
        Dictionary with sensitive values replaced by "[REDACTED]"
    """
    if not isinstance(data, dict):
        return data

    result = {}
    for key, value in data.items():
        key_lower = key.lower()
        if any(pattern in key_lower for pattern in SENSITIVE_PATTERNS):
            result[key] = "[REDACTED]"
        elif isinstance(value, dict):
            result[key] = redact_sensitive_data(value)
        elif isinstance(value, list):
            result[key] = [
                redact_sensitive_data(item) if isinstance(item, dict) else item for item in value
            ]
        else:
            result[key] = value
    return result


class JSONFormatter(logging.Formatter):
    """
    Custom JSON log formatter for structured logging.

    Produces logs compatible with:
    - ELK Stack (Elasticsearch, Logstash, Kibana)
    - Google Cloud Logging
    - AWS CloudWatch
    - Datadog
    - Sentry
    """

    def __init__(self, include_traceback: bool = True, redact_sensitive: bool = True):
        super().__init__()
        self.include_traceback = include_traceback
        self.redact_sensitive = redact_sensitive

    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON."""
        # Base log entry
        log_entry: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }

        # Add request context if available
        request_id = request_id_ctx.get()
        if request_id:
            log_entry["request_id"] = request_id

        user_id = user_id_ctx.get()
        if user_id:
            log_entry["user_id"] = user_id

        workspace_id = workspace_id_ctx.get()
        if workspace_id:
            log_entry["workspace_id"] = workspace_id

        # Add exception info if present
        if record.exc_info:
            if self.include_traceback:
                log_entry["exception"] = {
                    "type": record.exc_info[0].__name__ if record.exc_info[0] else None,
                    "message": str(record.exc_info[1]) if record.exc_info[1] else None,
                    "traceback": traceback.format_exception(*record.exc_info),
                }
            else:
                log_entry["exception"] = {
                    "type": record.exc_info[0].__name__ if record.exc_info[0] else None,
                    "message": str(record.exc_info[1]) if record.exc_info[1] else None,
                }

        # Add extra fields from record
        extra_keys = set(record.__dict__.keys()) - {
            "name",
            "msg",
            "args",
            "created",
            "filename",
            "funcName",
            "levelname",
            "levelno",
            "lineno",
            "module",
            "msecs",
            "pathname",
            "process",
            "processName",
            "relativeCreated",
            "stack_info",
            "exc_info",
            "exc_text",
            "thread",
            "threadName",
            "taskName",
            "message",
        }

        for key in extra_keys:
            value = getattr(record, key)
            if value is not None:
                log_entry[key] = value

        # Redact sensitive data if enabled
        if self.redact_sensitive:
            log_entry = redact_sensitive_data(log_entry)

        return json.dumps(log_entry, default=str, ensure_ascii=False)


class ContextualLogger(logging.Logger):
    """
    Logger with automatic context enrichment.

    Automatically includes request_id, user_id, and workspace_id
    in all log messages.
    """

    def _log(
        self,
        level: int,
        msg: object,
        args: tuple,
        exc_info: Any = None,
        extra: dict[str, Any] | None = None,
        stack_info: bool = False,
        stacklevel: int = 1,
    ) -> None:
        """Log with context enrichment."""
        extra = extra or {}

        # Add context from context vars if not already present
        if "request_id" not in extra:
            request_id = request_id_ctx.get()
            if request_id:
                extra["request_id"] = request_id

        if "user_id" not in extra:
            user_id = user_id_ctx.get()
            if user_id:
                extra["user_id"] = user_id

        if "workspace_id" not in extra:
            workspace_id = workspace_id_ctx.get()
            if workspace_id:
                extra["workspace_id"] = workspace_id

        super()._log(level, msg, args, exc_info, extra, stack_info, stacklevel + 1)


def setup_logging(
    level: str = "INFO",
    format_type: str = "json",
    include_traceback: bool = True,
    redact_sensitive: bool = True,
) -> None:
    """
    Configure structured logging for the application.

    Args:
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        format_type: 'json' for structured or 'text' for human-readable
        include_traceback: Include full tracebacks in error logs
        redact_sensitive: Redact sensitive data from logs
    """
    # Set the custom logger class
    logging.setLoggerClass(ContextualLogger)

    # Get root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    # Clear existing handlers
    root_logger.handlers.clear()

    # Create console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, level.upper(), logging.INFO))

    if format_type == "json":
        console_handler.setFormatter(
            JSONFormatter(
                include_traceback=include_traceback,
                redact_sensitive=redact_sensitive,
            )
        )
    else:
        # Human-readable format for development
        text_formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s:%(funcName)s:%(lineno)d | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        console_handler.setFormatter(text_formatter)

    root_logger.addHandler(console_handler)

    # Configure third-party loggers to be less verbose
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("neo4j").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """
    Get a contextual logger instance.

    Args:
        name: Logger name (typically __name__)

    Returns:
        ContextualLogger instance
    """
    return logging.getLogger(name)


def generate_request_id() -> str:
    """Generate a unique request ID."""
    return f"req_{uuid4().hex[:16]}"


def set_request_context(
    request_id: str | None = None,
    user_id: str | None = None,
    workspace_id: str | None = None,
) -> None:
    """
    Set request context for logging.

    Args:
        request_id: Unique request identifier
        user_id: User ID making the request
        workspace_id: Workspace ID for the request
    """
    if request_id:
        request_id_ctx.set(request_id)
    if user_id:
        user_id_ctx.set(user_id)
    if workspace_id:
        workspace_id_ctx.set(workspace_id)


def clear_request_context() -> None:
    """Clear request context after request completes."""
    request_id_ctx.set(None)
    user_id_ctx.set(None)
    workspace_id_ctx.set(None)


# Structured log helpers for common events
class LogEvents:
    """Structured log event helpers for consistency."""

    @staticmethod
    def document_processing_started(
        document_id: str,
        filename: str,
        file_type: str,
        file_size: int,
    ) -> dict[str, Any]:
        """Log document processing start."""
        return {
            "event": "document_processing_started",
            "document_id": document_id,
            "filename": filename,
            "file_type": file_type,
            "file_size_bytes": file_size,
        }

    @staticmethod
    def document_processing_completed(
        document_id: str,
        chunks_created: int,
        entities_extracted: int,
        processing_time_ms: float,
    ) -> dict[str, Any]:
        """Log document processing completion."""
        return {
            "event": "document_processing_completed",
            "document_id": document_id,
            "chunks_created": chunks_created,
            "entities_extracted": entities_extracted,
            "processing_time_ms": processing_time_ms,
        }

    @staticmethod
    def document_processing_failed(
        document_id: str,
        error: str,
        error_type: str,
    ) -> dict[str, Any]:
        """Log document processing failure."""
        return {
            "event": "document_processing_failed",
            "document_id": document_id,
            "error": error,
            "error_type": error_type,
        }

    @staticmethod
    def query_started(
        query_id: str,
        question: str,
        retrieval_method: str,
    ) -> dict[str, Any]:
        """Log query start."""
        return {
            "event": "query_started",
            "query_id": query_id,
            "question_length": len(question),
            "retrieval_method": retrieval_method,
        }

    @staticmethod
    def query_completed(
        query_id: str,
        chunks_retrieved: int,
        response_length: int,
        total_time_ms: float,
        retrieval_time_ms: float,
        generation_time_ms: float,
    ) -> dict[str, Any]:
        """Log query completion."""
        return {
            "event": "query_completed",
            "query_id": query_id,
            "chunks_retrieved": chunks_retrieved,
            "response_length": response_length,
            "total_time_ms": total_time_ms,
            "retrieval_time_ms": retrieval_time_ms,
            "generation_time_ms": generation_time_ms,
        }

    @staticmethod
    def api_request(
        method: str,
        path: str,
        status_code: int,
        duration_ms: float,
        client_ip: str | None = None,
    ) -> dict[str, Any]:
        """Log API request."""
        return {
            "event": "api_request",
            "method": method,
            "path": path,
            "status_code": status_code,
            "duration_ms": duration_ms,
            "client_ip": client_ip,
        }

    @staticmethod
    def database_query(
        database: str,
        operation: str,
        duration_ms: float,
        rows_affected: int | None = None,
    ) -> dict[str, Any]:
        """Log database query."""
        return {
            "event": "database_query",
            "database": database,
            "operation": operation,
            "duration_ms": duration_ms,
            "rows_affected": rows_affected,
        }

    @staticmethod
    def llm_request(
        provider: str,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        duration_ms: float,
    ) -> dict[str, Any]:
        """Log LLM API request."""
        return {
            "event": "llm_request",
            "provider": provider,
            "model": model,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
            "duration_ms": duration_ms,
        }

    @staticmethod
    def security_event(
        event_type: str,
        details: str,
        severity: str = "warning",
    ) -> dict[str, Any]:
        """Log security event."""
        return {
            "event": "security_event",
            "security_event_type": event_type,
            "details": details,
            "severity": severity,
        }
