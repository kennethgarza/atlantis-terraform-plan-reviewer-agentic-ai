"""Nodes module for Terraform Plan Reviewer."""

from terraform_reviewer.nodes.github_fetcher import (
    fetch_atlantis_comments,
    parse_terraform_plans,
)
from terraform_reviewer.nodes.context_fetcher import (
    fetch_diff_context,
    fetch_module_context,
    fetch_full_repo_context,
)
from terraform_reviewer.nodes.analysis import (
    analyze_deletions,
    compare_plan_to_diff,
    comprehensive_review,
)
from terraform_reviewer.nodes.output import (
    generate_review_markdown,
    post_review_comment,
)

__all__ = [
    # Ingestion
    "fetch_atlantis_comments",
    "parse_terraform_plans",
    # Context
    "fetch_diff_context",
    "fetch_module_context",
    "fetch_full_repo_context",
    # Analysis
    "analyze_deletions",
    "compare_plan_to_diff",
    "comprehensive_review",
    # Output
    "generate_review_markdown",
    "post_review_comment",
]
