"""State schema for Terraform Plan Reviewer LangGraph application."""

from typing import Annotated, Any, Literal, TypedDict

import operator
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class ReviewerState(TypedDict):
    """State schema for the Terraform plan reviewer graph.

    This state is passed through all nodes in the graph and accumulates
    information about the PR, plans, and review findings.
    """

    # PR Metadata
    pr_url: str
    """Full URL to the GitHub PR comment anchor"""

    pr_number: int
    """GitHub pull request number"""

    repo_owner: str
    """Repository owner/organization"""

    repo_name: str
    """Repository name"""

    # Atlantis Plan Data
    atlantis_comments: Annotated[list[str], operator.add]
    """Accumulated Atlantis plan comment text (concatenated across paginated comments)"""

    terraform_plans: list[dict[str, Any]]
    """Parsed Terraform plans, one per project"""

    # Code Context
    code_diff: str | None
    """PR file diff content"""

    changed_files: list[str]
    """List of changed file paths"""

    # Context Level Tracking (for progressive escalation)
    context_level: Literal["diff", "modules", "full"]
    """Current context escalation level: diff only, modules, or full repo"""

    module_context: dict[str, str] | None
    """Fetched Terraform module file contents"""

    full_repo_context: dict[str, str] | None
    """Full repository Terraform files"""

    # Review Analysis
    findings: Annotated[list[dict[str, Any]], operator.add]
    """Accumulated findings from all analysis nodes (deletions, diffs, security, etc.)"""

    needs_more_context: bool
    """Flag indicating if analysis needs more context (triggers escalation)"""

    # Review Output
    review_markdown: str | None
    """Generated review markdown to post to PR"""

    # Conversation History
    messages: Annotated[list[BaseMessage], add_messages]
    """Accumulated LangChain messages for conversation history"""


class ReviewerContext(TypedDict):
    """Runtime context passed to all nodes.

    This contains runtime configuration and service instances injected
    into the graph execution context.
    """

    github_token: str
    """GitHub personal access token for API calls"""

    ollama_url: str
    """Ollama server URL"""

    model_name: str
    """Ollama model name to use"""

    temperature: float
    """LLM temperature for response generation"""

    require_approval: bool
    """Whether human approval is required before posting"""

    atlantis_username: str
    """Username for Atlantis bot (for filtering comments)"""

    database_url: str | None
    """PostgreSQL connection string (optional, None = MemorySaver)"""

    verbose: bool
    """Enable verbose logging"""
