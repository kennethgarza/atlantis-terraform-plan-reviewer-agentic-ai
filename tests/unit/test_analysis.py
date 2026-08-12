"""Unit tests for analysis nodes."""

import json
import pytest
from unittest.mock import patch, MagicMock, ANY

from terraform_reviewer.nodes.analysis import (
    analyze_deletions,
    compare_plan_to_diff,
    comprehensive_review,
)
from terraform_reviewer.state import ReviewerState, ReviewerContext


class TestAnalyzeDeletions:
    """Tests for analyze_deletions node."""

    def test_analyze_deletions_no_plans(self):
        """Test analyze_deletions with no terraform plans."""
        state: ReviewerState = {
            "pr_url": "https://github.com/o/r/pull/1",
            "pr_number": 1,
            "repo_owner": "o",
            "repo_name": "r",
            "atlantis_comments": [],
            "findings": [],
            "context_level": "diff",
            "needs_more_context": False,
            "module_context": None,
            "full_repo_context": None,
            "terraform_plans": [],
            "code_diff": None,
            "changed_files": [],
            "review_markdown": None,
            "messages": [],
        }

        context: ReviewerContext = {
            "github_token": "ghp_test",
            "ollama_url": "http://localhost:11434",
            "model_name": "qwen",
            "temperature": 0.2,
            "require_approval": False,
            "atlantis_username": "atlantis",
            "database_url": None,
            "verbose": False,
        }

        result = analyze_deletions(state, context)

        assert result["findings"] == []
        assert "messages" in result

    @patch("terraform_reviewer.nodes.analysis.create_reviewer_llm")
    def test_analyze_deletions_with_plans(self, mock_create_llm):
        """Test analyze_deletions with terraform plans."""
        mock_llm = MagicMock()
        mock_create_llm.return_value = mock_llm

        # Mock LLM response
        findings = [
            {
                "severity": "high",
                "type": "unpaired_deletion",
                "resource": "aws_rds_instance.main",
                "explanation": "No create-before-destroy",
            }
        ]
        response_json = {"findings": findings}
        mock_llm.invoke.return_value = MagicMock(
            content=json.dumps(response_json)
        )

        state: ReviewerState = {
            "pr_url": "https://github.com/o/r/pull/1",
            "pr_number": 1,
            "repo_owner": "o",
            "repo_name": "r",
            "atlantis_comments": [],
            "findings": [],
            "context_level": "diff",
            "needs_more_context": False,
            "module_context": None,
            "full_repo_context": None,
            "terraform_plans": [
                {
                    "project": "proj",
                    "workspace": "default",
                    "plan_text": "Plan: 0 to add, 0 to change, 1 to destroy",
                }
            ],
            "code_diff": None,
            "changed_files": [],
            "review_markdown": None,
            "messages": [],
        }

        context: ReviewerContext = {
            "github_token": "ghp_test",
            "ollama_url": "http://localhost:11434",
            "model_name": "qwen",
            "temperature": 0.2,
            "require_approval": False,
            "atlantis_username": "atlantis",
            "database_url": None,
            "verbose": False,
        }

        result = analyze_deletions(state, context)

        assert len(result["findings"]) == 1
        assert result["findings"][0]["severity"] == "high"

    @patch("terraform_reviewer.nodes.analysis.create_reviewer_llm")
    def test_analyze_deletions_invalid_json_response(self, mock_create_llm):
        """Test analyze_deletions handles invalid JSON from LLM."""
        mock_llm = MagicMock()
        mock_create_llm.return_value = mock_llm
        mock_llm.invoke.return_value = MagicMock(content="Not valid JSON")

        state: ReviewerState = {
            "pr_url": "https://github.com/o/r/pull/1",
            "pr_number": 1,
            "repo_owner": "o",
            "repo_name": "r",
            "atlantis_comments": [],
            "findings": [],
            "context_level": "diff",
            "needs_more_context": False,
            "module_context": None,
            "full_repo_context": None,
            "terraform_plans": [
                {
                    "project": "proj",
                    "workspace": "default",
                    "plan_text": "Plan text",
                }
            ],
            "code_diff": None,
            "changed_files": [],
            "review_markdown": None,
            "messages": [],
        }

        context: ReviewerContext = {
            "github_token": "ghp_test",
            "ollama_url": "http://localhost:11434",
            "model_name": "qwen",
            "temperature": 0.2,
            "require_approval": False,
            "atlantis_username": "atlantis",
            "database_url": None,
            "verbose": False,
        }

        result = analyze_deletions(state, context)

        # Should return empty findings gracefully
        assert result["findings"] == []


class TestComparePlanToDiff:
    """Tests for compare_plan_to_diff node."""

    def test_compare_plan_to_diff_no_data(self):
        """Test compare_plan_to_diff with insufficient data."""
        state: ReviewerState = {
            "pr_url": "https://github.com/o/r/pull/1",
            "pr_number": 1,
            "repo_owner": "o",
            "repo_name": "r",
            "atlantis_comments": [],
            "findings": [],
            "context_level": "diff",
            "needs_more_context": False,
            "module_context": None,
            "full_repo_context": None,
            "terraform_plans": [],
            "code_diff": None,
            "changed_files": [],
            "review_markdown": None,
            "messages": [],
        }

        context: ReviewerContext = {
            "github_token": "ghp_test",
            "ollama_url": "http://localhost:11434",
            "model_name": "qwen",
            "temperature": 0.2,
            "require_approval": False,
            "atlantis_username": "atlantis",
            "database_url": None,
            "verbose": False,
        }

        result = compare_plan_to_diff(state, context)

        assert result["findings"] == []
        assert result["needs_more_context"] is False

    @patch("terraform_reviewer.nodes.analysis.create_reviewer_llm")
    def test_compare_plan_to_diff_sets_needs_more_context(self, mock_create_llm):
        """Test that compare_plan_to_diff can set needs_more_context."""
        mock_llm = MagicMock()
        mock_create_llm.return_value = mock_llm

        response_json = {
            "findings": [],
            "needs_more_context": True,
        }
        mock_llm.invoke.return_value = MagicMock(
            content=json.dumps(response_json)
        )

        state: ReviewerState = {
            "pr_url": "https://github.com/o/r/pull/1",
            "pr_number": 1,
            "repo_owner": "o",
            "repo_name": "r",
            "atlantis_comments": [],
            "findings": [],
            "context_level": "diff",
            "needs_more_context": False,
            "module_context": None,
            "full_repo_context": None,
            "terraform_plans": [
                {
                    "project": "proj",
                    "workspace": "default",
                    "plan_text": "Plan text",
                }
            ],
            "code_diff": "diff content",
            "changed_files": [],
            "review_markdown": None,
            "messages": [],
        }

        context: ReviewerContext = {
            "github_token": "ghp_test",
            "ollama_url": "http://localhost:11434",
            "model_name": "qwen",
            "temperature": 0.2,
            "require_approval": False,
            "atlantis_username": "atlantis",
            "database_url": None,
            "verbose": False,
        }

        result = compare_plan_to_diff(state, context)

        assert result["needs_more_context"] is True


class TestComprehensiveReview:
    """Tests for comprehensive_review node."""

    def test_comprehensive_review_no_plans(self):
        """Test comprehensive_review with no plans."""
        state: ReviewerState = {
            "pr_url": "https://github.com/o/r/pull/1",
            "pr_number": 1,
            "repo_owner": "o",
            "repo_name": "r",
            "atlantis_comments": [],
            "findings": [],
            "context_level": "diff",
            "needs_more_context": False,
            "module_context": None,
            "full_repo_context": None,
            "terraform_plans": [],
            "code_diff": None,
            "changed_files": [],
            "review_markdown": None,
            "messages": [],
        }

        context: ReviewerContext = {
            "github_token": "ghp_test",
            "ollama_url": "http://localhost:11434",
            "model_name": "qwen",
            "temperature": 0.2,
            "require_approval": False,
            "atlantis_username": "atlantis",
            "database_url": None,
            "verbose": False,
        }

        result = comprehensive_review(state, context)

        assert result["findings"] == []
        assert result["needs_more_context"] is False

    @patch("terraform_reviewer.nodes.analysis.create_reviewer_llm")
    def test_comprehensive_review_returns_findings(self, mock_create_llm):
        """Test comprehensive_review returns findings."""
        mock_llm = MagicMock()
        mock_create_llm.return_value = mock_llm

        findings = [
            {
                "severity": "medium",
                "type": "security_risk",
                "resource": "aws_security_group.main",
                "explanation": "Open to 0.0.0.0/0",
            },
            {
                "severity": "low",
                "type": "best_practice",
                "resource": "aws_s3_bucket.main",
                "explanation": "Missing versioning",
            },
        ]
        response_json = {"findings": findings}
        mock_llm.invoke.return_value = MagicMock(
            content=json.dumps(response_json)
        )

        state: ReviewerState = {
            "pr_url": "https://github.com/o/r/pull/1",
            "pr_number": 1,
            "repo_owner": "o",
            "repo_name": "r",
            "atlantis_comments": [],
            "findings": [],
            "context_level": "modules",
            "needs_more_context": False,
            "module_context": {"module/main.tf": "resource"},
            "full_repo_context": None,
            "terraform_plans": [
                {
                    "project": "proj",
                    "workspace": "default",
                    "plan_text": "Plan text",
                }
            ],
            "code_diff": "diff content",
            "changed_files": [],
            "review_markdown": None,
            "messages": [],
        }

        context: ReviewerContext = {
            "github_token": "ghp_test",
            "ollama_url": "http://localhost:11434",
            "model_name": "qwen",
            "temperature": 0.2,
            "require_approval": False,
            "atlantis_username": "atlantis",
            "database_url": None,
            "verbose": False,
        }

        result = comprehensive_review(state, context)

        assert len(result["findings"]) == 2
        severities = [f["severity"] for f in result["findings"]]
        assert "medium" in severities
        assert "low" in severities


class TestAnalysisNodeContext:
    """Tests for context passing to analysis nodes."""

    @patch("terraform_reviewer.nodes.analysis.create_reviewer_llm")
    def test_analysis_uses_context_config(self, mock_create_llm):
        """Test that analysis nodes use context configuration."""
        mock_llm = MagicMock()
        mock_create_llm.return_value = mock_llm
        mock_llm.invoke.return_value = MagicMock(
            content=json.dumps({"findings": []})
        )

        state: ReviewerState = {
            "pr_url": "https://github.com/o/r/pull/1",
            "pr_number": 1,
            "repo_owner": "o",
            "repo_name": "r",
            "atlantis_comments": [],
            "findings": [],
            "context_level": "diff",
            "needs_more_context": False,
            "module_context": None,
            "full_repo_context": None,
            "terraform_plans": [
                {
                    "project": "proj",
                    "workspace": "default",
                    "plan_text": "Plan",
                }
            ],
            "code_diff": "diff",
            "changed_files": [],
            "review_markdown": None,
            "messages": [],
        }

        context: ReviewerContext = {
            "github_token": "ghp_custom_token",
            "ollama_url": "http://custom:11434",
            "model_name": "custom_model",
            "temperature": 0.7,
            "require_approval": False,
            "atlantis_username": "atlantis",
            "database_url": None,
            "verbose": False,
        }

        analyze_deletions(state, context)

        # Verify LLM was created with context values
        mock_create_llm.assert_called_once()
        call_kwargs = mock_create_llm.call_args[1]
        assert call_kwargs["model_name"] == "custom_model"
        assert call_kwargs["temperature"] == 0.7
