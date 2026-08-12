"""GitHub API client for Terraform Plan Reviewer."""

import base64
import logging
import re
from typing import Optional

import httpx
from langchain_core.messages import AIMessage

logger = logging.getLogger(__name__)


class GitHubClient:
    """GitHub API client with retry logic and pagination support."""

    def __init__(self, token: str, base_url: str = "https://api.github.com"):
        """Initialize GitHub API client.

        Args:
            token: GitHub personal access token
            base_url: GitHub API base URL
        """
        self.token = token
        self.base_url = base_url
        self.headers = {
            "Authorization": f"token {token}",
            "Accept": "application/vnd.github.v3+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def get_pr_comments(
        self,
        repo_owner: str,
        repo_name: str,
        pr_number: int,
        from_comment_id: Optional[int] = None,
        username_filter: Optional[str] = None,
        max_retries: int = 3,
    ) -> list[dict]:
        """Fetch PR comments with pagination and optional filtering.

        Args:
            repo_owner: Repository owner
            repo_name: Repository name
            pr_number: Pull request number
            from_comment_id: Optional comment ID to start from
            username_filter: Optional username to filter comments
            max_retries: Maximum retry attempts for transient failures

        Returns:
            List of comment objects matching criteria

        Raises:
            Exception: If API calls fail after retries
        """
        comments = []
        page = 1
        found_start = from_comment_id is None  # If no start ID, include all

        while True:
            try:
                url = f"{self.base_url}/repos/{repo_owner}/{repo_name}/issues/{pr_number}/comments"
                params = {"page": page, "per_page": 100}

                response = httpx.get(
                    url,
                    headers=self.headers,
                    params=params,
                    timeout=30.0,
                )
                response.raise_for_status()

                page_comments = response.json()
                if not page_comments:
                    break

                for comment in page_comments:
                    # Start collecting once we find the anchor comment
                    if from_comment_id and comment["id"] == from_comment_id:
                        found_start = True

                    if found_start:
                        # Apply username filter if specified
                        if username_filter is None or comment["user"]["login"] == username_filter:
                            comments.append(comment)

                page += 1

            except httpx.HTTPError as e:
                if response.status_code in [502, 503, 408]:  # Transient errors
                    if max_retries > 0:
                        logger.warning(f"Transient error {response.status_code}, retrying... ({max_retries} retries left)")
                        max_retries -= 1
                        continue
                raise RuntimeError(f"GitHub API error: {e}") from e
            except Exception as e:
                raise RuntimeError(f"Failed to fetch PR comments: {e}") from e

        logger.info(f"Fetched {len(comments)} comments from PR #{pr_number}")
        return comments

    def get_pr_files(
        self,
        repo_owner: str,
        repo_name: str,
        pr_number: int,
    ) -> list[dict]:
        """Fetch list of files changed in a PR.

        Args:
            repo_owner: Repository owner
            repo_name: Repository name
            pr_number: Pull request number

        Returns:
            List of file objects with patch/diff information

        Raises:
            Exception: If API call fails
        """
        try:
            url = f"{self.base_url}/repos/{repo_owner}/{repo_name}/pulls/{pr_number}/files"
            params = {"per_page": 100}

            files = []
            page = 1

            while True:
                params["page"] = page
                response = httpx.get(
                    url,
                    headers=self.headers,
                    params=params,
                    timeout=30.0,
                )
                response.raise_for_status()

                page_files = response.json()
                if not page_files:
                    break

                files.extend(page_files)
                page += 1

            logger.info(f"Fetched {len(files)} changed files from PR #{pr_number}")
            return files

        except Exception as e:
            raise RuntimeError(f"Failed to fetch PR files: {e}") from e

    def get_file_content(
        self,
        repo_owner: str,
        repo_name: str,
        file_path: str,
        ref: str = "HEAD",
    ) -> str:
        """Fetch file content from repository.

        Args:
            repo_owner: Repository owner
            repo_name: Repository name
            file_path: Path to file relative to repo root
            ref: Git reference (branch, tag, or commit SHA)

        Returns:
            File content as string

        Raises:
            Exception: If file not found or API fails
        """
        try:
            url = f"{self.base_url}/repos/{repo_owner}/{repo_name}/contents/{file_path}"
            params = {"ref": ref}

            response = httpx.get(
                url,
                headers=self.headers,
                params=params,
                timeout=30.0,
            )
            response.raise_for_status()

            data = response.json()

            if data.get("type") == "file":
                # Decode base64 content
                content = base64.b64decode(data["content"]).decode("utf-8")
                return content
            else:
                raise RuntimeError(f"Path {file_path} is not a file")

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                logger.warning(f"File not found: {file_path}")
                return ""
            raise RuntimeError(f"Failed to fetch file {file_path}: {e}") from e
        except Exception as e:
            raise RuntimeError(f"Failed to fetch file content: {e}") from e

    def post_review_comment(
        self,
        repo_owner: str,
        repo_name: str,
        pr_number: int,
        body: str,
    ) -> dict:
        """Post a review comment to a PR.

        Args:
            repo_owner: Repository owner
            repo_name: Repository name
            pr_number: Pull request number
            body: Comment body in markdown

        Returns:
            Comment response object

        Raises:
            Exception: If API call fails
        """
        try:
            url = f"{self.base_url}/repos/{repo_owner}/{repo_name}/issues/{pr_number}/comments"

            response = httpx.post(
                url,
                headers=self.headers,
                json={"body": body},
                timeout=30.0,
            )
            response.raise_for_status()

            comment = response.json()
            logger.info(f"Posted review comment to PR #{pr_number}: {comment['html_url']}")
            return comment

        except Exception as e:
            raise RuntimeError(f"Failed to post review comment: {e}") from e

    @staticmethod
    def parse_pr_url(url: str) -> tuple[str, str, int, Optional[int]]:
        """Parse GitHub PR URL to extract components.

        Args:
            url: GitHub PR comment URL

        Returns:
            Tuple of (owner, repo, pr_number, comment_id or None)

        Raises:
            ValueError: If URL format is invalid
        """
        # Pattern: https://github.com/owner/repo/pull/123 or .../pull/123#issuecomment-456789
        pattern = r"https://github\.com/([^/]+)/([^/]+)/pull/(\d+)(?:#issuecomment-(\d+))?"
        match = re.match(pattern, url)

        if not match:
            raise ValueError(f"Invalid PR URL format: {url}")

        owner, repo, pr_num, comment_id = match.groups()
        return owner, repo, int(pr_num), int(comment_id) if comment_id else None
