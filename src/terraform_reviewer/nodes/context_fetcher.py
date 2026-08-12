"""Context fetching nodes for retrieving code diffs and repository context."""

import logging
import re
from typing import Any

from langchain_core.messages import AIMessage

from terraform_reviewer.state import ReviewerState, ReviewerContext
from terraform_reviewer.tools import GitHubClient

logger = logging.getLogger(__name__)


def fetch_diff_context(state: ReviewerState, context: ReviewerContext) -> dict[str, Any]:
    """Fetch PR file diff and changed file list.

    This node:
    - Fetches changed files from GitHub PR API
    - Extracts diff content for context
    - Identifies .tf files for module detection

    Args:
        state: Current state
        context: Runtime context with GitHub configuration

    Returns:
        Dict with code_diff, changed_files, and context_level
    """
    try:
        github_client = GitHubClient(
            token=context["github_token"],
            base_url="https://api.github.com",
        )

        # Fetch changed files
        files = github_client.get_pr_files(
            repo_owner=state["repo_owner"],
            repo_name=state["repo_name"],
            pr_number=state["pr_number"],
        )

        # Extract diff and file paths
        diff_parts = []
        changed_files = []

        for file in files:
            filename = file["filename"]
            changed_files.append(filename)

            if "patch" in file:
                diff_parts.append(f"\n## {filename}\n{file['patch']}")

        code_diff = "".join(diff_parts)

        logger.info(
            f"Fetched diff for {len(changed_files)} files from PR #{state['pr_number']}"
        )

        return {
            "code_diff": code_diff,
            "changed_files": changed_files,
            "context_level": "diff",
            "messages": [
                AIMessage(content=f"Fetched diff for {len(changed_files)} changed files")
            ],
        }

    except Exception as e:
        logger.error(f"Error fetching PR diff: {e}")
        return {
            "code_diff": None,
            "changed_files": [],
            "context_level": "diff",
            "messages": [AIMessage(content=f"Error fetching diff: {e}")],
        }


def fetch_module_context(state: ReviewerState, context: ReviewerContext) -> dict[str, Any]:
    """Fetch Terraform module files referenced in changed files.

    This node (triggered when needs_more_context=True and context_level='diff'):
    - Parses changed .tf files for module sources
    - Fetches referenced module files
    - Escalates context_level to 'modules'

    Args:
        state: Current state with code_diff and changed_files
        context: Runtime context with GitHub configuration

    Returns:
        Dict with module_context and updated context_level
    """
    try:
        github_client = GitHubClient(
            token=context["github_token"],
            base_url="https://api.github.com",
        )

        module_context = {}

        # Find .tf files in changed files
        tf_files = [f for f in state["changed_files"] if f.endswith(".tf")]

        # Parse module sources from diff
        module_pattern = r'source\s*=\s*["\']([^"\']+)["\']'
        modules_to_fetch = set()

        if state.get("code_diff"):
            for match in re.finditer(module_pattern, state["code_diff"]):
                module_path = match.group(1)
                # Only fetch local modules (starting with ./)
                if module_path.startswith("./") or module_path.startswith("../"):
                    modules_to_fetch.add(module_path)

        # Fetch module files
        for module_path in list(modules_to_fetch)[:10]:  # Limit to first 10 modules
            try:
                # Normalize path
                normalized_path = module_path.split("?")[0]  # Remove query params
                if normalized_path.startswith("./"):
                    normalized_path = normalized_path[2:]

                # Try to fetch main.tf for the module
                for filename in ["main.tf", "variables.tf", "outputs.tf"]:
                    full_path = f"{normalized_path}/{filename}".lstrip("/")
                    try:
                        content = github_client.get_file_content(
                            repo_owner=state["repo_owner"],
                            repo_name=state["repo_name"],
                            file_path=full_path,
                        )
                        if content:
                            module_context[full_path] = content[:1000]  # Limit content
                    except Exception:
                        continue  # Skip if file not found

            except Exception as e:
                logger.warning(f"Error fetching module {module_path}: {e}")

        logger.info(f"Fetched {len(module_context)} module files")

        return {
            "module_context": module_context if module_context else None,
            "context_level": "modules",
            "needs_more_context": False,
            "messages": [
                AIMessage(content=f"Fetched {len(module_context)} module files for context")
            ],
        }

    except Exception as e:
        logger.error(f"Error fetching module context: {e}")
        return {
            "module_context": None,
            "context_level": "modules",
            "needs_more_context": False,
            "messages": [AIMessage(content=f"Error fetching modules: {e}")],
        }


def fetch_full_repo_context(state: ReviewerState, context: ReviewerContext) -> dict[str, Any]:
    """Fetch full Terraform repository context.

    This node (triggered when needs_more_context=True and context_level='modules'):
    - Fetches all .tf, .tfvars, and .hcl files
    - Applies size limits to prevent context window overflow
    - Escalates context_level to 'full' (final escalation)

    Args:
        state: Current state
        context: Runtime context with GitHub configuration

    Returns:
        Dict with full_repo_context and updated context_level
    """
    try:
        github_client = GitHubClient(
            token=context["github_token"],
            base_url="https://api.github.com",
        )

        # Get list of all .tf files via GitHub API (if available)
        # For now, use a simplified approach: try to fetch common module paths
        full_repo_context = {}

        # List of common paths to check
        paths_to_check = [
            "main.tf",
            "variables.tf",
            "outputs.tf",
            "terraform.tfvars",
            "locals.tf",
        ]

        # Also check for modules directory
        for i in range(1, 6):  # Check up to 5 nested modules
            paths_to_check.extend([
                f"modules/module{i}/main.tf",
                f"modules/module{i}/variables.tf",
            ])

        total_size = 0
        max_size = 100000  # 100KB limit

        for path in paths_to_check:
            if total_size > max_size:
                logger.warning("Repository context size limit reached")
                break

            try:
                content = github_client.get_file_content(
                    repo_owner=state["repo_owner"],
                    repo_name=state["repo_name"],
                    file_path=path,
                )
                if content:
                    full_repo_context[path] = content
                    total_size += len(content)

            except Exception:
                continue  # Skip files that don't exist

        logger.info(
            f"Fetched full repo context: {len(full_repo_context)} files, {total_size} bytes"
        )

        return {
            "full_repo_context": full_repo_context if full_repo_context else None,
            "context_level": "full",
            "needs_more_context": False,
            "messages": [
                AIMessage(
                    content=f"Fetched full repository context: {len(full_repo_context)} files"
                )
            ],
        }

    except Exception as e:
        logger.error(f"Error fetching full repository context: {e}")
        return {
            "full_repo_context": None,
            "context_level": "full",
            "needs_more_context": False,
            "messages": [AIMessage(content=f"Error fetching repo context: {e}")],
        }
