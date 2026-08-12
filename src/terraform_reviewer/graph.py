"""LangGraph state machine for Terraform plan review workflow."""

import logging
from typing import Any

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

from terraform_reviewer.state import ReviewerState, ReviewerContext
from terraform_reviewer.nodes import (
    fetch_atlantis_comments,
    parse_terraform_plans,
    fetch_diff_context,
    fetch_module_context,
    fetch_full_repo_context,
    analyze_deletions,
    compare_plan_to_diff,
    comprehensive_review,
    generate_review_markdown,
    post_review_comment,
)

logger = logging.getLogger(__name__)


def _make_node_with_context(node_func, context: ReviewerContext):
    """Wrap node function with context injection.

    Args:
        node_func: Node function that takes (state, context)
        context: ReviewerContext to inject

    Returns:
        Wrapped function that takes only state
    """

    def wrapped(state: ReviewerState) -> dict[str, Any]:
        return node_func(state, context)

    return wrapped


def build_graph(context: ReviewerContext, checkpointer=None) -> Any:
    """Build and compile the LangGraph workflow.

    Args:
        context: Runtime context with configuration
        checkpointer: Optional checkpointer for state persistence (default: MemorySaver)

    Returns:
        Compiled graph ready for invocation
    """
    if checkpointer is None:
        checkpointer = MemorySaver()

    graph = StateGraph(ReviewerState)

    # Add nodes with context injection
    graph.add_node(
        "fetch_comments",
        _make_node_with_context(fetch_atlantis_comments, context),
    )
    graph.add_node(
        "parse_plans",
        _make_node_with_context(parse_terraform_plans, context),
    )
    graph.add_node(
        "fetch_diff",
        _make_node_with_context(fetch_diff_context, context),
    )
    graph.add_node(
        "analyze_deletions",
        _make_node_with_context(analyze_deletions, context),
    )
    graph.add_node(
        "compare_plan_diff",
        _make_node_with_context(compare_plan_to_diff, context),
    )
    graph.add_node(
        "fetch_modules",
        _make_node_with_context(fetch_module_context, context),
    )
    graph.add_node(
        "fetch_full_repo",
        _make_node_with_context(fetch_full_repo_context, context),
    )
    graph.add_node(
        "comprehensive_review",
        _make_node_with_context(comprehensive_review, context),
    )
    graph.add_node(
        "generate_markdown",
        _make_node_with_context(generate_review_markdown, context),
    )
    graph.add_node(
        "post_comment",
        _make_node_with_context(post_review_comment, context),
    )

    # Define workflow edges
    # Start: fetch comments and parse plans in parallel
    graph.add_edge(START, "fetch_comments")
    graph.add_edge("fetch_comments", "parse_plans")

    # Parse plans -> analyze deletions and fetch diff (parallel)
    graph.add_edge("parse_plans", "analyze_deletions")
    graph.add_edge("parse_plans", "fetch_diff")

    # Analysis parallel path: both deletions and diff comparison
    # They should merge back to comprehensive review
    graph.add_edge("analyze_deletions", "compare_plan_diff")

    # Conditional routing after compare_plan_diff
    def route_on_context_level(state: ReviewerState):
        """Route to context escalation or comprehensive review."""
        if state.get("needs_more_context"):
            if state.get("context_level") == "diff":
                return "fetch_modules"
            elif state.get("context_level") == "modules":
                return "fetch_full_repo"
        return "comprehensive_review"

    graph.add_conditional_edges("compare_plan_diff", route_on_context_level)

    # Context escalation edges
    graph.add_edge("fetch_modules", "comprehensive_review")
    graph.add_edge("fetch_full_repo", "comprehensive_review")

    # Comprehensive review -> output generation
    graph.add_edge("comprehensive_review", "generate_markdown")

    # Output generation -> posting
    def route_on_approval(state: ReviewerState):
        """Route based on approval requirement."""
        if context.get("require_approval"):
            # In this version, we would need interactive approval
            # For now, always post
            return "post_comment"
        return "post_comment"

    graph.add_conditional_edges("generate_markdown", route_on_approval)

    # Posting -> end
    graph.add_edge("post_comment", END)

    # Compile with checkpointer
    compiled = graph.compile(
        checkpointer=checkpointer,
        interrupt_before=[],  # Can add nodes here for manual approval
    )

    logger.info("Compiled Terraform Plan Reviewer graph")
    return compiled
