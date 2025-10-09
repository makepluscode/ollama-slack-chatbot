"""Application configuration using Pydantic Settings."""

from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings with validation."""

    # Slack Configuration
    slack_bot_token: str = Field(
        ...,
        min_length=40,
        description="Slack Bot User OAuth Token (xoxb-*)",
    )
    slack_app_token: str = Field(
        ...,
        min_length=40,
        description="Slack App-Level Token for Socket Mode (xapp-*)",
    )
    slack_channel_id: str = Field(
        ...,
        description="Primary Slack channel ID to monitor (C0XXXXXXXXX)",
    )
    slack_channels: str = Field(
        default="",
        description="Additional channel IDs (comma-separated)",
    )

    # Ollama Configuration
    ollama_model: str = Field(
        default="gemma3:12b",
        description="Default Ollama model to use",
    )
    ollama_host: str = Field(
        default="http://localhost:11434",
        description="Ollama API endpoint URL",
    )
    ollama_timeout: int = Field(
        default=60,
        ge=10,
        le=300,
        description="Ollama API timeout in seconds",
    )
    ollama_max_retries: int = Field(
        default=3,
        ge=1,
        le=10,
        description="Maximum retry attempts for Ollama API calls",
    )

    # Performance
    max_concurrent_requests: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Maximum concurrent request processing",
    )

    # Logging Configuration
    log_level: str = Field(
        default="INFO",
        description="Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)",
    )
    log_file: str = Field(
        default="logs/app.log",
        description="Log file path",
    )
    log_format: Literal["text", "json"] = Field(
        default="text",
        description="Log output format",
    )

    # Environment
    environment: Literal["development", "staging", "production"] = Field(
        default="development",
        description="Application environment",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("slack_bot_token")
    @classmethod
    def validate_bot_token(cls, v: str) -> str:
        """Validate Slack bot token format."""
        if not v.startswith("xoxb-"):
            raise ValueError("Slack bot token must start with 'xoxb-'")
        return v

    @field_validator("slack_app_token")
    @classmethod
    def validate_app_token(cls, v: str) -> str:
        """Validate Slack app token format."""
        if not v.startswith("xapp-"):
            raise ValueError("Slack app token must start with 'xapp-'")
        return v

    @field_validator("slack_channel_id")
    @classmethod
    def validate_channel_id(cls, v: str) -> str:
        """Validate Slack channel ID format."""
        if not v.startswith("C") or len(v) != 11:
            raise ValueError("Slack channel ID must start with 'C' and be 11 characters long")
        return v

    @field_validator("ollama_host")
    @classmethod
    def validate_ollama_host(cls, v: str) -> str:
        """Validate Ollama host URL format."""
        if not v.startswith(("http://", "https://")):
            raise ValueError("Ollama host must be a valid HTTP/HTTPS URL")
        # Remove trailing slash
        return v.rstrip("/")

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Validate and normalize log level."""
        valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        v_upper = v.upper()
        if v_upper not in valid_levels:
            raise ValueError(f"Log level must be one of: {', '.join(valid_levels)}")
        return v_upper

    def get_monitored_channels(self) -> list[str]:
        """Get list of all channels to monitor.

        Returns:
            List of channel IDs including primary and additional channels.
        """
        channels = [self.slack_channel_id]
        if self.slack_channels:
            additional = [c.strip() for c in self.slack_channels.split(",") if c.strip()]
            channels.extend(additional)
        # Remove duplicates while preserving order
        return list(dict.fromkeys(channels))

    def get_log_file_path(self) -> Path:
        """Get log file path as Path object.

        Returns:
            Path object for the log file.
        """
        return Path(self.log_file)

    @property
    def is_production(self) -> bool:
        """Check if running in production environment.

        Returns:
            True if environment is production.
        """
        return self.environment == "production"

    @property
    def is_development(self) -> bool:
        """Check if running in development environment.

        Returns:
            True if environment is development.
        """
        return self.environment == "development"


# Singleton instance
settings = Settings()
