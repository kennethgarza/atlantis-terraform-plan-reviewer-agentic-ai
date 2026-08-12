"""Configuration management for Terraform Plan Reviewer."""

from typing import Optional

from pydantic import Field, HttpUrl, field_validator
from pydantic_settings import BaseSettings


class ReviewerSettings(BaseSettings):
    """Configuration settings for Terraform Plan Reviewer application."""

    # GitHub Configuration
    github_token: str = Field(..., description="GitHub personal access token")
    github_base_url: str = Field(
        default="https://api.github.com",
        description="GitHub API base URL"
    )

    # Ollama Configuration
    ollama_url: HttpUrl = Field(
        default="http://localhost:11434",
        description="Ollama server URL"
    )
    model_name: str = Field(
        default="qwen",
        description="Ollama model name to use for analysis"
    )
    temperature: float = Field(
        default=0.2,
        description="Temperature for LLM responses (0.0-1.0, lower = more focused)"
    )

    # Atlantis Configuration
    atlantis_username: str = Field(
        default="atlantis",
        description="GitHub username for Atlantis bot"
    )

    # Review Configuration
    require_approval: bool = Field(
        default=False,
        description="Require human approval before posting review"
    )

    # Database Configuration
    database_url: Optional[str] = Field(
        default=None,
        description="PostgreSQL connection string for checkpointing (leave empty for MemorySaver)"
    )

    # Logging Configuration
    log_level: str = Field(
        default="INFO",
        description="Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)"
    )
    verbose: bool = Field(
        default=False,
        description="Enable verbose logging"
    )

    class Config:
        """Pydantic settings configuration."""

        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False

    @field_validator("temperature")
    @classmethod
    def validate_temperature(cls, v: float) -> float:
        """Validate temperature is between 0.0 and 1.0."""
        if not 0.0 <= v <= 1.0:
            raise ValueError("Temperature must be between 0.0 and 1.0")
        return v

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Validate log level is valid."""
        valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if v.upper() not in valid_levels:
            raise ValueError(f"Log level must be one of {valid_levels}")
        return v.upper()


def load_settings() -> ReviewerSettings:
    """Load and validate settings from environment variables.

    Returns:
        ReviewerSettings: Validated configuration settings

    Raises:
        ValueError: If required settings are missing or invalid
    """
    try:
        settings = ReviewerSettings()
        return settings
    except Exception as e:
        raise RuntimeError(f"Failed to load configuration: {e}") from e
