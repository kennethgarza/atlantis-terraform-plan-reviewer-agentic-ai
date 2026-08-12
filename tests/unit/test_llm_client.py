"""Unit tests for LLM client."""

import pytest
from unittest.mock import patch, MagicMock

from terraform_reviewer.tools.llm_client import (
    create_reviewer_llm,
    get_terraform_reviewer_system_prompt,
    get_plan_comparison_prompt,
    get_comprehensive_review_prompt,
)


class TestCreateReviewerLlm:
    """Tests for create_reviewer_llm function."""

    @patch("terraform_reviewer.tools.llm_client.ChatOllama")
    def test_create_llm_default_params(self, mock_chat_ollama):
        """Test creating LLM with default parameters."""
        mock_instance = MagicMock()
        mock_chat_ollama.return_value = mock_instance

        llm = create_reviewer_llm(
            ollama_url="http://localhost:11434",
            model_name="qwen",
        )

        mock_chat_ollama.assert_called_once()
        call_kwargs = mock_chat_ollama.call_args[1]
        assert call_kwargs["model"] == "qwen"
        assert call_kwargs["temperature"] == 0.2

    @patch("terraform_reviewer.tools.llm_client.ChatOllama")
    def test_create_llm_custom_temperature(self, mock_chat_ollama):
        """Test creating LLM with custom temperature."""
        mock_instance = MagicMock()
        mock_chat_ollama.return_value = mock_instance

        llm = create_reviewer_llm(
            ollama_url="http://localhost:11434",
            model_name="llama2",
            temperature=0.5,
        )

        call_kwargs = mock_chat_ollama.call_args[1]
        assert call_kwargs["temperature"] == 0.5

    @patch("terraform_reviewer.tools.llm_client.ChatOllama")
    def test_create_llm_invalid_temperature_low(self, mock_chat_ollama):
        """Test that invalid low temperature raises ValueError."""
        with pytest.raises(ValueError) as exc_info:
            create_reviewer_llm(
                ollama_url="http://localhost:11434",
                model_name="qwen",
                temperature=-0.1,
            )

        assert "temperature" in str(exc_info.value).lower()

    @patch("terraform_reviewer.tools.llm_client.ChatOllama")
    def test_create_llm_invalid_temperature_high(self, mock_chat_ollama):
        """Test that invalid high temperature raises ValueError."""
        with pytest.raises(ValueError) as exc_info:
            create_reviewer_llm(
                ollama_url="http://localhost:11434",
                model_name="qwen",
                temperature=1.1,
            )

        assert "temperature" in str(exc_info.value).lower()

    @patch("terraform_reviewer.tools.llm_client.ChatOllama")
    def test_create_llm_boundary_temperatures(self, mock_chat_ollama):
        """Test boundary values for temperature."""
        mock_instance = MagicMock()
        mock_chat_ollama.return_value = mock_instance

        # Test 0.0
        llm1 = create_reviewer_llm(
            ollama_url="http://localhost:11434",
            model_name="qwen",
            temperature=0.0,
        )
        assert llm1 is not None

        # Test 1.0
        llm2 = create_reviewer_llm(
            ollama_url="http://localhost:11434",
            model_name="qwen",
            temperature=1.0,
        )
        assert llm2 is not None

    @patch("terraform_reviewer.tools.llm_client.ChatOllama")
    def test_create_llm_ollama_parameters(self, mock_chat_ollama):
        """Test that Ollama-specific parameters are set."""
        mock_instance = MagicMock()
        mock_chat_ollama.return_value = mock_instance

        llm = create_reviewer_llm(
            ollama_url="http://custom:11434",
            model_name="custom_model",
            temperature=0.3,
        )

        call_kwargs = mock_chat_ollama.call_args[1]
        assert "base_url" in call_kwargs
        assert "top_p" in call_kwargs
        assert "top_k" in call_kwargs
        assert call_kwargs["top_p"] == 0.9
        assert call_kwargs["top_k"] == 40

    @patch("terraform_reviewer.tools.llm_client.ChatOllama")
    def test_create_llm_exception_handling(self, mock_chat_ollama):
        """Test that initialization errors are wrapped in ValueError."""
        mock_chat_ollama.side_effect = Exception("Connection failed")

        with pytest.raises(ValueError) as exc_info:
            create_reviewer_llm(
                ollama_url="http://invalid:11434",
                model_name="qwen",
            )

        assert "Failed to initialize" in str(exc_info.value)


class TestSystemPrompt:
    """Tests for system prompt generation."""

    def test_get_terraform_reviewer_system_prompt(self):
        """Test that system prompt is generated."""
        prompt = get_terraform_reviewer_system_prompt()

        assert isinstance(prompt, str)
        assert len(prompt) > 0
        assert "Terraform" in prompt

    def test_system_prompt_contains_responsibilities(self):
        """Test that system prompt includes review responsibilities."""
        prompt = get_terraform_reviewer_system_prompt()

        responsibilities = [
            "Dangerous Deletions",
            "Plan-Diff Alignment",
            "Security Risks",
            "Cost Implications",
            "Best Practices",
            "Pattern Drift",
        ]

        for responsibility in responsibilities:
            assert responsibility in prompt

    def test_system_prompt_json_format(self):
        """Test that system prompt mentions JSON format."""
        prompt = get_terraform_reviewer_system_prompt()

        assert "json" in prompt.lower()
        assert "findings" in prompt.lower()

    def test_system_prompt_severity_levels(self):
        """Test that severity levels are documented."""
        prompt = get_terraform_reviewer_system_prompt()

        assert "high" in prompt.lower()
        assert "medium" in prompt.lower()
        assert "low" in prompt.lower()


class TestPlanComparisonPrompt:
    """Tests for plan comparison prompt generation."""

    def test_get_plan_comparison_prompt(self):
        """Test plan comparison prompt generation."""
        prompt = get_plan_comparison_prompt(
            terraform_plan="Plan: 1 to add, 0 to change, 0 to destroy",
            code_diff="+resource aws_s3_bucket",
        )

        assert isinstance(prompt, str)
        assert "Plan" in prompt
        assert "Plan: 1 to add" in prompt
        assert "+resource aws_s3_bucket" in prompt

    def test_plan_comparison_prompt_contains_instructions(self):
        """Test that prompt contains analysis instructions."""
        prompt = get_plan_comparison_prompt(
            terraform_plan="Plan text",
            code_diff="diff text",
        )

        assert "compare" in prompt.lower() or "comparison" in prompt.lower()

    def test_plan_comparison_prompt_context_level(self):
        """Test that context level is included in prompt."""
        prompt = get_plan_comparison_prompt(
            terraform_plan="Plan",
            code_diff="diff",
            current_context="modules",
        )

        assert "modules" in prompt.lower()


class TestComprehensiveReviewPrompt:
    """Tests for comprehensive review prompt generation."""

    def test_get_comprehensive_review_prompt_minimal(self):
        """Test comprehensive review prompt with minimal data."""
        prompt = get_comprehensive_review_prompt(
            terraform_plans=[
                {
                    "project": "project1",
                    "workspace": "default",
                    "plan_text": "Plan content",
                }
            ],
        )

        assert isinstance(prompt, str)
        assert "project1" in prompt
        assert "Plan content" in prompt

    def test_get_comprehensive_review_prompt_multiple_plans(self):
        """Test comprehensive review prompt with multiple plans."""
        plans = [
            {
                "project": "proj1",
                "workspace": "dev",
                "plan_text": "Plan 1",
            },
            {
                "project": "proj2",
                "workspace": "prod",
                "plan_text": "Plan 2",
            },
        ]

        prompt = get_comprehensive_review_prompt(terraform_plans=plans)

        assert "proj1" in prompt
        assert "proj2" in prompt
        assert "Plan 1" in prompt
        assert "Plan 2" in prompt

    def test_get_comprehensive_review_prompt_with_context(self):
        """Test comprehensive review prompt with context files."""
        plans = [
            {
                "project": "proj1",
                "workspace": "default",
                "plan_text": "Plan",
            }
        ]
        context_files = {
            "modules/vpc/main.tf": "resource vpc {}",
            "main.tf": "module vpc {}",
        }

        prompt = get_comprehensive_review_prompt(
            terraform_plans=plans,
            context_files=context_files,
        )

        assert "vpc" in prompt.lower()
        assert "module" in prompt.lower()

    def test_comprehensive_review_prompt_analysis_aspects(self):
        """Test that prompt covers all analysis aspects."""
        prompt = get_comprehensive_review_prompt(
            terraform_plans=[
                {
                    "project": "proj",
                    "workspace": "default",
                    "plan_text": "Plan",
                }
            ],
        )

        aspects = [
            "Security",
            "Cost",
            "Best Practices",
            "Pattern",
            "Lifecycle",
        ]

        for aspect in aspects:
            assert aspect in prompt


class TestPromptConsistency:
    """Tests for prompt consistency and format."""

    def test_all_prompts_return_strings(self):
        """Test that all prompt functions return strings."""
        system_prompt = get_terraform_reviewer_system_prompt()
        comparison_prompt = get_plan_comparison_prompt("plan", "diff")
        comprehensive_prompt = get_comprehensive_review_prompt(
            [{"project": "p", "workspace": "d", "plan_text": "t"}]
        )

        assert all(isinstance(p, str) for p in [
            system_prompt,
            comparison_prompt,
            comprehensive_prompt,
        ])

    def test_prompts_include_system_context(self):
        """Test that analysis prompts include system context."""
        comparison_prompt = get_plan_comparison_prompt("plan", "diff")
        comprehensive_prompt = get_comprehensive_review_prompt(
            [{"project": "p", "workspace": "d", "plan_text": "t"}]
        )

        # Both should include reference to system prompt or its content
        assert "review" in comparison_prompt.lower()
        assert "review" in comprehensive_prompt.lower()

    def test_prompts_are_non_empty(self):
        """Test that all prompts are non-empty."""
        prompts = [
            get_terraform_reviewer_system_prompt(),
            get_plan_comparison_prompt("plan", "diff"),
            get_comprehensive_review_prompt(
                [{"project": "p", "workspace": "d", "plan_text": "t"}]
            ),
        ]

        for prompt in prompts:
            assert len(prompt) > 100  # Should be substantial


class TestPromptStructure:
    """Tests for prompt structure and formatting."""

    def test_system_prompt_has_json_schema(self):
        """Test that system prompt documents JSON schema."""
        prompt = get_terraform_reviewer_system_prompt()

        assert "findings" in prompt
        assert "severity" in prompt
        assert "type" in prompt

    def test_plan_comparison_includes_instructions(self):
        """Test that plan comparison prompt has clear instructions."""
        prompt = get_plan_comparison_prompt("plan", "diff")

        # Should ask to compare/verify
        assert "compare" in prompt.lower() or "verify" in prompt.lower()

    def test_comprehensive_prompt_structure(self):
        """Test comprehensive prompt is well-structured."""
        prompt = get_comprehensive_review_prompt(
            [{"project": "p", "workspace": "d", "plan_text": "t"}]
        )

        # Should have sections for different analysis types
        analysis_keywords = ["Security", "Cost", "Practices"]
        found_keywords = sum(
            1 for keyword in analysis_keywords if keyword in prompt
        )
        assert found_keywords >= 2  # Should have multiple analysis sections
