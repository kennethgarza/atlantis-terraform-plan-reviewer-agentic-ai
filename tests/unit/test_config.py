"""Unit tests for configuration system."""

import os
import pytest
from unittest.mock import patch, MagicMock
from pydantic import ValidationError

from terraform_reviewer.config import ReviewerSettings, load_settings


class TestReviewerSettingsValidation:
    """Tests for ReviewerSettings validation."""

    def test_valid_settings_creation(self):
        """Test creating valid ReviewerSettings."""
        settings = ReviewerSettings(
            github_token="ghp_test_token_123",
            ollama_url="http://localhost:11434",
            model_name="qwen",
            temperature=0.2,
            atlantis_username="atlantis",
            log_level="INFO",
        )

        assert settings.github_token == "ghp_test_token_123"
        assert settings.model_name == "qwen"
        assert settings.temperature == 0.2
        assert settings.log_level == "INFO"

    def test_temperature_validation_too_low(self):
        """Test temperature validation for values < 0."""
        with pytest.raises(ValidationError) as exc_info:
            ReviewerSettings(
                github_token="ghp_test_token",
                temperature=-0.1,
            )

        assert "temperature" in str(exc_info.value).lower()

    def test_temperature_validation_too_high(self):
        """Test temperature validation for values > 1."""
        with pytest.raises(ValidationError) as exc_info:
            ReviewerSettings(
                github_token="ghp_test_token",
                temperature=1.1,
            )

        assert "temperature" in str(exc_info.value).lower()

    def test_temperature_boundary_low(self):
        """Test temperature validation at boundary (0.0)."""
        settings = ReviewerSettings(
            github_token="ghp_test_token",
            temperature=0.0,
        )
        assert settings.temperature == 0.0

    def test_temperature_boundary_high(self):
        """Test temperature validation at boundary (1.0)."""
        settings = ReviewerSettings(
            github_token="ghp_test_token",
            temperature=1.0,
        )
        assert settings.temperature == 1.0

    def test_log_level_validation_invalid(self):
        """Test invalid log level."""
        with pytest.raises(ValidationError) as exc_info:
            ReviewerSettings(
                github_token="ghp_test_token",
                log_level="INVALID",
            )

        assert "log_level" in str(exc_info.value).lower()

    def test_log_level_validation_valid_values(self):
        """Test all valid log levels."""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

        for level in valid_levels:
            settings = ReviewerSettings(
                github_token="ghp_test_token",
                log_level=level,
            )
            assert settings.log_level == level

    def test_github_token_required(self):
        """Test that GitHub token is required."""
        with pytest.raises(ValidationError) as exc_info:
            ReviewerSettings()

        assert "github_token" in str(exc_info.value).lower()

    def test_default_values(self):
        """Test default configuration values."""
        settings = ReviewerSettings(
            github_token="ghp_test_token",
        )

        assert settings.github_base_url == "https://api.github.com"
        assert settings.ollama_url == "http://localhost:11434"
        assert settings.model_name == "qwen"
        assert settings.temperature == 0.2
        assert settings.atlantis_username == "atlantis"
        assert settings.require_approval is False
        assert settings.log_level == "INFO"
        assert settings.verbose is False
        assert settings.database_url is None

    def test_require_approval_false_by_default(self):
        """Test REQUIRE_APPROVAL defaults to false."""
        settings = ReviewerSettings(
            github_token="ghp_test_token",
        )

        assert settings.require_approval is False


class TestLoadSettings:
    """Tests for load_settings() function."""

    @patch.dict(
        os.environ,
        {
            "GITHUB_TOKEN": "ghp_test_from_env",
            "OLLAMA_URL": "http://custom:11434",
            "MODEL_NAME": "custom_model",
            "TEMPERATURE": "0.5",
            "LOG_LEVEL": "DEBUG",
        },
    )
    def test_load_settings_from_environment(self):
        """Test loading settings from environment variables."""
        settings = load_settings()

        assert settings.github_token == "ghp_test_from_env"
        assert settings.ollama_url == "http://custom:11434"
        assert settings.model_name == "custom_model"
        assert settings.temperature == 0.5
        assert settings.log_level == "DEBUG"

    @patch.dict(os.environ, {"GITHUB_TOKEN": "ghp_test"}, clear=True)
    def test_load_settings_minimal(self):
        """Test loading settings with minimal required configuration."""
        settings = load_settings()

        assert settings.github_token == "ghp_test"
        # Should use defaults for other values
        assert settings.temperature == 0.2
        assert settings.model_name == "qwen"

    @patch.dict(os.environ, {"REQUIRE_APPROVAL": "true"}, clear=True)
    def test_load_settings_require_approval_true(self):
        """Test parsing REQUIRE_APPROVAL=true."""
        with patch.dict(os.environ, {"GITHUB_TOKEN": "ghp_test"}):
            settings = load_settings()
            assert settings.require_approval is True

    @patch.dict(os.environ, {"REQUIRE_APPROVAL": "false"}, clear=True)
    def test_load_settings_require_approval_false(self):
        """Test parsing REQUIRE_APPROVAL=false."""
        with patch.dict(os.environ, {"GITHUB_TOKEN": "ghp_test"}):
            settings = load_settings()
            assert settings.require_approval is False

    @patch.dict(os.environ, {"VERBOSE": "true"}, clear=True)
    def test_load_settings_verbose_true(self):
        """Test parsing VERBOSE=true."""
        with patch.dict(os.environ, {"GITHUB_TOKEN": "ghp_test"}):
            settings = load_settings()
            assert settings.verbose is True

    @patch.dict(os.environ, {}, clear=True)
    def test_load_settings_missing_github_token(self):
        """Test that missing GITHUB_TOKEN raises error."""
        with pytest.raises(Exception):  # Will raise ValueError or ValidationError
            load_settings()

    @patch.dict(os.environ, {"GITHUB_TOKEN": "ghp_test", "TEMPERATURE": "invalid"}, clear=True)
    def test_load_settings_invalid_temperature(self):
        """Test that invalid TEMPERATURE raises error."""
        with pytest.raises(Exception):
            load_settings()

    @patch.dict(os.environ, {"GITHUB_TOKEN": "ghp_test", "LOG_LEVEL": "INVALID"}, clear=True)
    def test_load_settings_invalid_log_level(self):
        """Test that invalid LOG_LEVEL raises error."""
        with pytest.raises(Exception):
            load_settings()

    @patch.dict(
        os.environ,
        {
            "GITHUB_TOKEN": "ghp_test",
            "DATABASE_URL": "postgresql://user:pass@localhost/db",
        },
    )
    def test_load_settings_with_database_url(self):
        """Test loading database URL configuration."""
        settings = load_settings()

        assert settings.database_url == "postgresql://user:pass@localhost/db"

    @patch.dict(
        os.environ,
        {
            "GITHUB_TOKEN": "ghp_test",
            "GITHUB_BASE_URL": "https://github.company.com/api/v3",
        },
    )
    def test_load_settings_custom_github_base_url(self):
        """Test loading custom GitHub base URL."""
        settings = load_settings()

        assert settings.github_base_url == "https://github.company.com/api/v3"

    @patch.dict(
        os.environ,
        {
            "GITHUB_TOKEN": "ghp_test",
            "ATLANTIS_USERNAME": "custom_atlantis_bot",
        },
    )
    def test_load_settings_custom_atlantis_username(self):
        """Test loading custom Atlantis username."""
        settings = load_settings()

        assert settings.atlantis_username == "custom_atlantis_bot"


class TestSettingsIntegration:
    """Integration tests for configuration system."""

    def test_settings_from_dict(self):
        """Test creating settings from dictionary."""
        config_dict = {
            "github_token": "ghp_test",
            "ollama_url": "http://localhost:11434",
            "temperature": 0.2,
        }

        settings = ReviewerSettings(**config_dict)
        assert settings.github_token == "ghp_test"

    def test_settings_model_dump(self):
        """Test exporting settings as dictionary."""
        settings = ReviewerSettings(
            github_token="ghp_test",
            temperature=0.7,
        )

        data = settings.model_dump()
        assert isinstance(data, dict)
        assert data["github_token"] == "ghp_test"
        assert data["temperature"] == 0.7

    def test_settings_json_serializable(self):
        """Test that settings can be serialized to JSON."""
        import json

        settings = ReviewerSettings(
            github_token="ghp_test",
            temperature=0.5,
        )

        # Should not raise
        json_str = json.dumps(settings.model_dump())
        assert "github_token" in json_str
