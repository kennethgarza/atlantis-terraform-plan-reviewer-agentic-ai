"""Unit tests for state schema and reducers."""

import operator
import pytest
from langchain_core.messages import AIMessage, BaseMessage

from terraform_reviewer.state import ReviewerState, ReviewerContext


class TestReviewerStateCreation:
    """Tests for ReviewerState creation and initialization."""

    def test_create_empty_state(self):
        """Test creating empty ReviewerState with all fields."""
        state: ReviewerState = {
            "pr_url": "https://github.com/owner/repo/pull/1",
            "pr_number": 1,
            "repo_owner": "owner",
            "repo_name": "repo",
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

        assert state["pr_number"] == 1
        assert state["repo_owner"] == "owner"
        assert len(state["atlantis_comments"]) == 0

    def test_state_with_data(self):
        """Test creating ReviewerState with data."""
        state: ReviewerState = {
            "pr_url": "https://github.com/owner/repo/pull/123",
            "pr_number": 123,
            "repo_owner": "owner",
            "repo_name": "repo",
            "atlantis_comments": ["comment1", "comment2"],
            "findings": [{"severity": "high", "type": "deletion"}],
            "context_level": "modules",
            "needs_more_context": True,
            "module_context": {"path/main.tf": "resource"},
            "full_repo_context": None,
            "terraform_plans": [{"project": "proj1", "plan_text": "Plan"}],
            "code_diff": "diff content",
            "changed_files": ["main.tf"],
            "review_markdown": "# Review",
            "messages": [],
        }

        assert state["pr_number"] == 123
        assert state["context_level"] == "modules"
        assert len(state["atlantis_comments"]) == 2
        assert len(state["findings"]) == 1


class TestListReducerBehavior:
    """Tests for operator.add reducer behavior with lists."""

    def test_add_comments_accumulation(self):
        """Test that comments accumulate using operator.add."""
        # Simulating state update with reducer
        existing: list[str] = ["comment1"]
        update: list[str] = ["comment2", "comment3"]

        result = operator.add(existing, update)
        assert len(result) == 3
        assert "comment1" in result
        assert "comment2" in result

    def test_add_findings_accumulation(self):
        """Test that findings accumulate using operator.add."""
        existing: list[dict] = [{"severity": "high"}]
        update: list[dict] = [{"severity": "medium"}]

        result = operator.add(existing, update)
        assert len(result) == 2
        assert result[0]["severity"] == "high"
        assert result[1]["severity"] == "medium"

    def test_add_empty_lists(self):
        """Test accumulating empty lists."""
        existing: list[str] = []
        update: list[str] = ["item"]

        result = operator.add(existing, update)
        assert result == ["item"]

    def test_add_preserves_order(self):
        """Test that operator.add preserves order."""
        existing = ["a", "b"]
        update = ["c", "d"]

        result = operator.add(existing, update)
        assert result == ["a", "b", "c", "d"]


class TestMessageReducer:
    """Tests for LangChain message reducer."""

    def test_message_accumulation(self):
        """Test that messages can be accumulated."""
        from langgraph.graph.message import add_messages

        existing: list[BaseMessage] = [AIMessage(content="msg1")]
        update: list[BaseMessage] = [AIMessage(content="msg2")]

        result = add_messages(existing, update)
        assert len(result) >= 2  # add_messages may merge/update messages
        assert any("msg1" in str(m) for m in result)
        assert any("msg2" in str(m) for m in result)

    def test_message_with_ai_messages(self):
        """Test with AI messages."""
        from langgraph.graph.message import add_messages

        existing = [AIMessage(content="AI response 1")]
        update = [AIMessage(content="AI response 2")]

        result = add_messages(existing, update)
        assert len(result) >= 2


class TestReviewerContextCreation:
    """Tests for ReviewerContext creation."""

    def test_create_full_context(self):
        """Test creating complete ReviewerContext."""
        context: ReviewerContext = {
            "github_token": "ghp_token",
            "ollama_url": "http://localhost:11434",
            "model_name": "qwen",
            "temperature": 0.2,
            "require_approval": False,
            "atlantis_username": "atlantis",
            "database_url": None,
            "verbose": False,
        }

        assert context["github_token"] == "ghp_token"
        assert context["temperature"] == 0.2
        assert context["require_approval"] is False

    def test_context_with_database(self):
        """Test ReviewerContext with database URL."""
        context: ReviewerContext = {
            "github_token": "ghp_token",
            "ollama_url": "http://localhost:11434",
            "model_name": "qwen",
            "temperature": 0.2,
            "require_approval": False,
            "atlantis_username": "atlantis",
            "database_url": "postgresql://user:pass@host/db",
            "verbose": True,
        }

        assert context["database_url"] is not None
        assert "postgresql" in context["database_url"]


class TestStateFields:
    """Tests for individual state fields."""

    def test_context_level_values(self):
        """Test valid context_level values."""
        valid_levels = ["diff", "modules", "full"]

        for level in valid_levels:
            state: ReviewerState = {
                "pr_url": "https://github.com/o/r/pull/1",
                "pr_number": 1,
                "repo_owner": "o",
                "repo_name": "r",
                "atlantis_comments": [],
                "findings": [],
                "context_level": level,  # type: ignore
                "needs_more_context": False,
                "module_context": None,
                "full_repo_context": None,
                "terraform_plans": [],
                "code_diff": None,
                "changed_files": [],
                "review_markdown": None,
                "messages": [],
            }
            assert state["context_level"] == level

    def test_module_context_dict_or_none(self):
        """Test that module_context can be dict or None."""
        state1: ReviewerState = {
            "pr_url": "https://github.com/o/r/pull/1",
            "pr_number": 1,
            "repo_owner": "o",
            "repo_name": "r",
            "atlantis_comments": [],
            "findings": [],
            "context_level": "diff",
            "needs_more_context": False,
            "module_context": {"path": "content"},
            "full_repo_context": None,
            "terraform_plans": [],
            "code_diff": None,
            "changed_files": [],
            "review_markdown": None,
            "messages": [],
        }

        state2: ReviewerState = {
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

        assert state1["module_context"] is not None
        assert state2["module_context"] is None

    def test_terraform_plans_list(self):
        """Test terraform_plans as list of dicts."""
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
                    "project": "proj1",
                    "workspace": "default",
                    "plan_text": "Plan: 1 to add",
                },
                {
                    "project": "proj2",
                    "workspace": "prod",
                    "plan_text": "Plan: 0 changes",
                },
            ],
            "code_diff": None,
            "changed_files": [],
            "review_markdown": None,
            "messages": [],
        }

        assert len(state["terraform_plans"]) == 2
        assert state["terraform_plans"][0]["project"] == "proj1"

    def test_findings_structure(self):
        """Test findings list structure."""
        finding = {
            "severity": "high",
            "type": "unpaired_deletion",
            "resource": "aws_rds_instance.main",
            "explanation": "Deletion without create-before-destroy",
        }

        state: ReviewerState = {
            "pr_url": "https://github.com/o/r/pull/1",
            "pr_number": 1,
            "repo_owner": "o",
            "repo_name": "r",
            "atlantis_comments": [],
            "findings": [finding],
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

        assert state["findings"][0]["severity"] == "high"
        assert state["findings"][0]["type"] == "unpaired_deletion"


class TestStateIntegration:
    """Integration tests for state schema."""

    def test_state_flow_through_accumulation(self):
        """Test simulated state flow with accumulation."""
        # Initial state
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

        # Simulate ingestion node
        state["atlantis_comments"] = operator.add(
            state["atlantis_comments"], ["comment1"]
        )
        assert len(state["atlantis_comments"]) == 1

        # Simulate analysis node
        state["findings"] = operator.add(
            state["findings"],
            [{"severity": "high", "type": "deletion"}],
        )
        assert len(state["findings"]) == 1

        # Simulate another analysis
        state["findings"] = operator.add(
            state["findings"],
            [{"severity": "medium", "type": "security"}],
        )
        assert len(state["findings"]) == 2

        # Verify accumulation
        severities = [f["severity"] for f in state["findings"]]
        assert "high" in severities
        assert "medium" in severities
