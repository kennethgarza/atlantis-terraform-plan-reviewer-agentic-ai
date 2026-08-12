"""Pytest configuration and shared fixtures."""

import pytest
from unittest.mock import MagicMock

from terraform_reviewer.state import ReviewerState, ReviewerContext


@pytest.fixture
def reviewer_context() -> ReviewerContext:
    """Fixture providing default ReviewerContext."""
    return {
        "github_token": "ghp_test_token",
        "ollama_url": "http://localhost:11434",
        "model_name": "qwen",
        "temperature": 0.2,
        "require_approval": False,
        "atlantis_username": "atlantis",
        "database_url": None,
        "verbose": False,
    }


@pytest.fixture
def empty_reviewer_state() -> ReviewerState:
    """Fixture providing empty ReviewerState."""
    return {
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


@pytest.fixture
def reviewer_state_with_plans() -> ReviewerState:
    """Fixture providing ReviewerState with terraform plans."""
    return {
        "pr_url": "https://github.com/owner/repo/pull/123",
        "pr_number": 123,
        "repo_owner": "owner",
        "repo_name": "repo",
        "atlantis_comments": [
            "### 1. dir: `prod` workspace: `default`\n\n"
            "Plan: 1 to add, 0 to change, 1 to destroy\n\n"
            "```hcl\n+ resource aws_instance new {}\n- resource aws_instance old {}\n```"
        ],
        "findings": [],
        "context_level": "diff",
        "needs_more_context": False,
        "module_context": None,
        "full_repo_context": None,
        "terraform_plans": [
            {
                "project": "prod",
                "workspace": "default",
                "plan_text": "+ resource aws_instance new {}\n- resource aws_instance old {}",
                "changes": {"create": 1, "update": 0, "delete": 1},
                "index": 0,
            }
        ],
        "code_diff": "--- a/main.tf\n+++ b/main.tf\n+resource aws_instance new {}",
        "changed_files": ["main.tf"],
        "review_markdown": None,
        "messages": [],
    }


@pytest.fixture
def mock_github_response():
    """Fixture providing a mock GitHub API response."""
    response = MagicMock()
    response.status_code = 200
    response.headers = {"content-type": "application/json"}
    return response


@pytest.fixture
def mock_atlantis_comment():
    """Fixture providing a mock Atlantis comment."""
    return {
        "id": 123456789,
        "body": """### 1. dir: `terraform/prod` workspace: `default`

Plan: 2 to add, 1 to change, 1 to destroy

```hcl
Terraform will perform the following actions:

  # aws_instance.example will be created
  + resource "aws_instance" "example" {
      + ami           = "ami-0c55b159cbfafe1f0"
      + instance_type = "t2.micro"
    }

  # aws_s3_bucket.old will be destroyed
  - resource "aws_s3_bucket" "old" {
      - bucket = "my-old-bucket"
    }
```

Plan: 2 to add, 1 to change, 1 to destroy

**To apply this plan, comment:**
```
atlantis apply -p prod
```""",
        "user": {"login": "atlantis"},
        "created_at": "2024-01-15T10:30:00Z",
        "updated_at": "2024-01-15T10:30:00Z",
        "html_url": "https://github.com/owner/repo/pull/123#issuecomment-123456789",
    }


@pytest.fixture
def mock_pr_files():
    """Fixture providing mock PR files from GitHub API."""
    return [
        {
            "filename": "terraform/prod/main.tf",
            "type": "modified",
            "status": "modified",
            "additions": 10,
            "deletions": 5,
            "changes": 15,
            "patch": """--- a/terraform/prod/main.tf
+++ b/terraform/prod/main.tf
@@ -1,5 +1,10 @@
 resource "aws_instance" "example" {
+  ami           = "ami-0c55b159cbfafe1f0"
   instance_type = "t2.micro"
-  availability_zone = "us-east-1a"
 }
 
+resource "aws_s3_bucket" "app" {
+  bucket = "my-app-bucket"
+  acl    = "private"
+}""",
        },
        {
            "filename": "terraform/prod/variables.tf",
            "type": "added",
            "status": "added",
            "additions": 5,
            "deletions": 0,
            "changes": 5,
            "patch": """--- /dev/null
+++ b/terraform/prod/variables.tf
@@ -0,0 +1,5 @@
+variable "instance_type" {
+  type    = string
+  default = "t2.micro"
+}""",
        },
    ]


@pytest.fixture
def mock_ollama_response():
    """Fixture providing mock Ollama LLM response."""
    import json
    
    response = {
        "findings": [
            {
                "severity": "high",
                "type": "unpaired_deletion",
                "resource": "aws_s3_bucket.old",
                "explanation": "S3 bucket deleted without matching creation",
            },
            {
                "severity": "medium",
                "type": "best_practice",
                "resource": "aws_s3_bucket.app",
                "explanation": "S3 bucket should have versioning enabled",
            },
        ],
        "needs_more_context": False,
    }
    return json.dumps(response)


# Pytest configuration
def pytest_configure(config):
    """Configure pytest with custom markers."""
    config.addinivalue_line(
        "markers", "unit: mark test as a unit test"
    )
    config.addinivalue_line(
        "markers", "integration: mark test as an integration test"
    )
    config.addinivalue_line(
        "markers", "slow: mark test as slow running"
    )
