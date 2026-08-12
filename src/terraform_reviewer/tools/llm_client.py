"""LLM client for Terraform Plan Reviewer using Ollama."""

import logging
from typing import Any

from langchain_ollama import ChatOllama
from langchain_core.language_model import BaseLanguageModel

logger = logging.getLogger(__name__)


def create_reviewer_llm(
    ollama_url: str,
    model_name: str,
    temperature: float = 0.2,
) -> BaseLanguageModel:
    """Create and configure Ollama LLM for Terraform plan review.

    Args:
        ollama_url: Ollama server URL
        model_name: Model name to use (e.g., 'qwen')
        temperature: Temperature for response generation (0.0-1.0)

    Returns:
        Configured ChatOllama instance

    Raises:
        ValueError: If configuration is invalid
    """
    if temperature < 0.0 or temperature > 1.0:
        raise ValueError("Temperature must be between 0.0 and 1.0")

    try:
        llm = ChatOllama(
            base_url=str(ollama_url),
            model=model_name,
            temperature=temperature,
            top_p=0.9,
            top_k=40,
            num_predict=2048,
            repeat_penalty=1.1,
        )

        logger.info(f"Initialized LLM: {model_name} at {ollama_url} (temperature={temperature})")
        return llm

    except Exception as e:
        raise ValueError(f"Failed to initialize Ollama LLM: {e}") from e


def get_terraform_reviewer_system_prompt() -> str:
    """Get system prompt for Terraform plan review.

    Returns:
        System prompt string for LLM context
    """
    return """You are an expert Terraform infrastructure reviewer. Your role is to analyze Terraform plans
and code changes to identify issues, risks, and improvements.

## Your Review Responsibilities

1. **Dangerous Deletions**: Identify resource deletions that lack proper create-before-destroy or destroy-then-create pairing
2. **Plan-Diff Alignment**: Verify that infrastructure changes match the code modifications
3. **Security Risks**: Flag open security groups (0.0.0.0/0), public resources, overly permissive IAM policies
4. **Cost Implications**: Identify expensive resource changes or new high-cost resources
5. **Best Practices**: Check for proper tagging, naming conventions, lifecycle rules, backup configurations
6. **Pattern Drift**: Detect deviations from established patterns in existing Terraform code

## Response Format

You MUST respond with valid JSON containing a list of findings. Do not include any text outside the JSON block.

```json
{
  "findings": [
    {
      "severity": "high|medium|low",
      "type": "unpaired_deletion|plan_diff_mismatch|security_risk|cost_implication|best_practice|pattern_drift",
      "resource": "resource_address",
      "explanation": "Brief explanation of the issue"
    }
  ],
  "needs_more_context": false
}
```

## Guidelines

- Only include HIGH severity for critical issues (data loss risk, major security holes)
- Use MEDIUM for notable issues (suboptimal patterns, non-compliant practices)
- Use LOW for suggestions and improvements
- Set `needs_more_context` to true only if you genuinely cannot determine findings with available information
- Keep explanations concise but clear
- Focus on actionable findings
- Do not hallucinate or invent issues"""


def get_plan_comparison_prompt(
    terraform_plan: str,
    code_diff: str,
    current_context: str = "diff",
) -> str:
    """Generate prompt for comparing Terraform plan to code diff.

    Args:
        terraform_plan: Terraform plan text
        code_diff: Git diff of changed files
        current_context: Current context level (diff, modules, full)

    Returns:
        Formatted prompt for LLM
    """
    return f"""Analyze this Terraform plan and compare it to the code changes.

## Terraform Plan
```
{terraform_plan}
```

## Code Changes (Diff)
```
{code_diff}
```

## Current Context Level: {current_context}

Determine if the infrastructure changes logically match the code modifications:
- Do the resources being created/updated/deleted align with the code changes?
- Are there any discrepancies or unexpected changes?
- Do you need more context to determine if the changes are correct?

{get_terraform_reviewer_system_prompt()}"""


def get_comprehensive_review_prompt(
    terraform_plans: list[dict[str, Any]],
    context_files: dict[str, str] | None = None,
) -> str:
    """Generate comprehensive review prompt for all aspects.

    Args:
        terraform_plans: List of parsed Terraform plans
        context_files: Optional file contents for context

    Returns:
        Formatted prompt for LLM
    """
    plans_text = "\n".join([
        f"## Project: {plan.get('project', 'unknown')}\nWorkspace: {plan.get('workspace', 'default')}\n"
        f"```\n{plan.get('plan_text', 'No plan text')}\n```"
        for plan in terraform_plans
    ])

    context_text = ""
    if context_files:
        context_text = "\n## Related Code Context\n"
        for path, content in list(context_files.items())[:5]:  # Limit to first 5 files
            context_text += f"\n### {path}\n```\n{content[:500]}...\n```"

    return f"""Perform a comprehensive review of these Terraform plans.

{plans_text}

{context_text}

Analyze for:
1. Dangerous deletions without proper lifecycle management
2. Resources matching code changes
3. Security risks and misconfigurations
4. Cost implications of changes
5. Best practice violations
6. Deviations from established patterns

{get_terraform_reviewer_system_prompt()}"""
