"""Ingestion nodes for fetching Atlantis comments and parsing plans."""

import logging
import re
from typing import Any

from langchain_core.messages import AIMessage

from terraform_reviewer.state import ReviewerState, ReviewerContext
from terraform_reviewer.tools import GitHubClient

logger = logging.getLogger(__name__)


def fetch_atlantis_comments(state: ReviewerState, context: ReviewerContext) -> dict[str, Any]:
    """Fetch Atlantis plan comments from GitHub PR.

    This node:
    - Fetches PR comments using GitHub API
    - Filters by Atlantis username (configurable)
    - Accumulates plan text into atlantis_comments field

    Args:
        state: Current state
        context: Runtime context with GitHub configuration

    Returns:
        Dict with atlantis_comments and messages
    """
    try:
        github_client = GitHubClient(
            token=context["github_token"],
            base_url="https://api.github.com",
        )

        # Fetch comments from GitHub API
        comments = github_client.get_pr_comments(
            repo_owner=state["repo_owner"],
            repo_name=state["repo_name"],
            pr_number=state["pr_number"],
            username_filter=context["atlantis_username"],
        )

        # Extract plan text from comments
        plan_texts = []
        for comment in comments:
            plan_texts.append(comment["body"])

        accumulated_text = "\n\n---\n\n".join(plan_texts)

        logger.info(f"Fetched {len(comments)} Atlantis comments from PR #{state['pr_number']}")

        return {
            "atlantis_comments": [accumulated_text],
            "messages": [
                AIMessage(content=f"Fetched {len(comments)} Atlantis plan comments from PR")
            ],
        }

    except Exception as e:
        logger.error(f"Error fetching Atlantis comments: {e}")
        raise


def parse_terraform_plans(state: ReviewerState) -> dict[str, Any]:
    """Parse Terraform plans from accumulated Atlantis comments.

    This node:
    - Extracts plan text for each project
    - Parses resource changes (creates, updates, deletes, replacements)
    - Structures plans as list of dicts with project metadata

    Args:
        state: Current state with atlantis_comments

    Returns:
        Dict with terraform_plans
    """
    try:
        atlantis_text = " ".join(state["atlantis_comments"])

        # Pattern to find project headers and their plans
        # Format: ### 1. dir: `project1` workspace: `default`
        project_pattern = r"###\s+\d+\.\s+dir:\s+`([^`]+)`\s+workspace:\s+`([^`]+)`"

        # Find all project headers
        projects = re.finditer(project_pattern, atlantis_text)
        parsed_plans = []

        for idx, project_match in enumerate(projects):
            project_dir = project_match.group(1)
            workspace = project_match.group(2)
            start_pos = project_match.end()

            # Find next project header or end of text
            next_project = re.search(project_pattern, atlantis_text[start_pos:])
            end_pos = start_pos + next_project.start() if next_project else len(atlantis_text)

            plan_section = atlantis_text[start_pos:end_pos]

            # Extract plan text from code fence
            code_fence_pattern = r"```(?:hcl|terraform|bash)?\s*\n(.*?)\n```"
            code_match = re.search(code_fence_pattern, plan_section, re.DOTALL)
            plan_text = code_match.group(1) if code_match else plan_section

            # Parse resource changes
            plan_summary_pattern = r"Plan:\s+(\d+)\s+to add,\s+(\d+)\s+to change,\s+(\d+)\s+to destroy"
            summary_match = re.search(plan_summary_pattern, plan_text)

            changes = {
                "create": int(summary_match.group(1)) if summary_match else 0,
                "update": int(summary_match.group(2)) if summary_match else 0,
                "delete": int(summary_match.group(3)) if summary_match else 0,
            }

            parsed_plans.append({
                "project": project_dir,
                "workspace": workspace,
                "plan_text": plan_text.strip(),
                "changes": changes,
                "index": idx,
            })

        logger.info(f"Parsed {len(parsed_plans)} Terraform plans")

        return {
            "terraform_plans": parsed_plans,
            "messages": [AIMessage(content=f"Parsed {len(parsed_plans)} Terraform plans")],
        }

    except Exception as e:
        logger.error(f"Error parsing Terraform plans: {e}")
        # Return empty plans on error rather than failing completely
        return {
            "terraform_plans": [],
            "messages": [AIMessage(content=f"Error parsing plans: {e}")],
        }
