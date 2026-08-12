"""Analysis nodes for Terraform plan review using LLM."""

import json
import logging
from typing import Any

from langchain_core.messages import AIMessage

from terraform_reviewer.state import ReviewerState, ReviewerContext
from terraform_reviewer.tools import create_reviewer_llm, get_terraform_reviewer_system_prompt

logger = logging.getLogger(__name__)


def analyze_deletions(state: ReviewerState, context: ReviewerContext) -> dict[str, Any]:
    """Analyze Terraform plan for dangerous deletions.

    This node:
    - Uses LLM to identify dangerous deletions
    - Checks for missing create-before-destroy or destroy-then-create pairing
    - Returns structured findings

    Args:
        state: Current state with terraform_plans
        context: Runtime context with LLM configuration

    Returns:
        Dict with findings from deletion analysis
    """
    try:
        if not state.get("terraform_plans"):
            return {
                "findings": [],
                "messages": [AIMessage(content="No Terraform plans to analyze for deletions")],
            }

        llm = create_reviewer_llm(
            ollama_url=str(context["ollama_url"]),
            model_name=context["model_name"],
            temperature=context["temperature"],
        )

        # Compile plan text
        plans_text = "\n\n---\n\n".join([
            f"## Project: {plan.get('project', 'unknown')}\n```\n{plan.get('plan_text', '')}\n```"
            for plan in state["terraform_plans"]
        ])

        # Prompt for deletion analysis
        prompt = f"""You are a Terraform expert reviewing plans for dangerous deletions.

Analyze these Terraform plans for resource deletions that do NOT have proper lifecycle management:

{plans_text}

Identify any DANGEROUS deletions - resources being deleted without:
1. A matching create in the same plan (create-before-destroy)
2. A matching create in the code diff (destroy-then-create pattern)

{get_terraform_reviewer_system_prompt()}"""

        # Call LLM
        message = llm.invoke(prompt)
        response_text = message.content

        # Parse JSON response
        try:
            # Extract JSON from response
            json_start = response_text.find("{")
            json_end = response_text.rfind("}") + 1

            if json_start >= 0 and json_end > json_start:
                json_str = response_text[json_start:json_end]
                response_data = json.loads(json_str)
                findings = response_data.get("findings", [])
            else:
                logger.warning("No JSON found in LLM response")
                findings = []

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM response as JSON: {e}")
            findings = []

        logger.info(f"Deletion analysis found {len(findings)} issues")

        return {
            "findings": findings,
            "messages": [
                AIMessage(content=f"Deletion analysis complete: {len(findings)} issues found")
            ],
        }

    except Exception as e:
        logger.error(f"Error in deletion analysis: {e}")
        return {
            "findings": [],
            "messages": [AIMessage(content=f"Error in deletion analysis: {e}")],
        }


def compare_plan_to_diff(state: ReviewerState, context: ReviewerContext) -> dict[str, Any]:
    """Compare Terraform plan changes to code diff.

    This node:
    - Uses LLM to compare plan changes against code modifications
    - Identifies misalignments between plan and diff
    - Flags if more context is needed for confident analysis

    Args:
        state: Current state with terraform_plans and code_diff
        context: Runtime context with LLM configuration

    Returns:
        Dict with findings and needs_more_context flag
    """
    try:
        if not state.get("terraform_plans") or not state.get("code_diff"):
            return {
                "findings": [],
                "needs_more_context": False,
                "messages": [
                    AIMessage(content="Insufficient data for plan-diff comparison")
                ],
            }

        llm = create_reviewer_llm(
            ollama_url=str(context["ollama_url"]),
            model_name=context["model_name"],
            temperature=context["temperature"],
        )

        # Compile plan text
        plans_text = "\n\n---\n\n".join([
            f"## Project: {plan.get('project', 'unknown')}\n```\n{plan.get('plan_text', '')}\n```"
            for plan in state["terraform_plans"]
        ])

        # Prompt for comparison
        prompt = f"""You are a Terraform expert verifying plan changes match code changes.

## Terraform Plans
{plans_text}

## Code Changes (Diff)
```
{state['code_diff']}
```

## Analysis Task

Compare the Terraform plan changes to the code modifications:
1. Do the resource creations match new code in the diff?
2. Do the resource updates correspond to modified code?
3. Do the deletions correspond to removed code?
4. Are there any unexpected changes not reflected in code?

If you cannot confidently determine alignment (e.g., need to see related modules),
set `needs_more_context` to true.

{get_terraform_reviewer_system_prompt()}"""

        # Call LLM
        message = llm.invoke(prompt)
        response_text = message.content

        # Parse JSON response
        try:
            json_start = response_text.find("{")
            json_end = response_text.rfind("}") + 1

            if json_start >= 0 and json_end > json_start:
                json_str = response_text[json_start:json_end]
                response_data = json.loads(json_str)
                findings = response_data.get("findings", [])
                needs_more_context = response_data.get("needs_more_context", False)
            else:
                logger.warning("No JSON found in LLM response")
                findings = []
                needs_more_context = False

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM response as JSON: {e}")
            findings = []
            needs_more_context = False

        logger.info(
            f"Plan-diff comparison complete: {len(findings)} issues, "
            f"needs_more_context={needs_more_context}"
        )

        return {
            "findings": findings,
            "needs_more_context": needs_more_context,
            "messages": [
                AIMessage(
                    content=f"Plan-diff comparison: {len(findings)} issues, "
                    f"more context needed={needs_more_context}"
                )
            ],
        }

    except Exception as e:
        logger.error(f"Error in plan-diff comparison: {e}")
        return {
            "findings": [],
            "needs_more_context": True,
            "messages": [AIMessage(content=f"Error in plan-diff comparison: {e}")],
        }


def comprehensive_review(state: ReviewerState, context: ReviewerContext) -> dict[str, Any]:
    """Comprehensive multi-aspect Terraform review.

    This node:
    - Reviews for security risks, cost implications, best practices, pattern drift
    - Uses additional context if available (modules, full repo)
    - Signals if more context is needed

    Args:
        state: Current state with terraform_plans and optional context files
        context: Runtime context with LLM configuration

    Returns:
        Dict with comprehensive findings
    """
    try:
        if not state.get("terraform_plans"):
            return {
                "findings": [],
                "needs_more_context": False,
                "messages": [AIMessage(content="No plans for comprehensive review")],
            }

        llm = create_reviewer_llm(
            ollama_url=str(context["ollama_url"]),
            model_name=context["model_name"],
            temperature=context["temperature"],
        )

        # Compile plan text
        plans_text = "\n\n---\n\n".join([
            f"## Project: {plan.get('project', 'unknown')}\n```\n{plan.get('plan_text', '')}\n```"
            for plan in state["terraform_plans"]
        ])

        # Build context section
        context_text = ""
        if state.get("module_context"):
            context_text += "\n## Module Context\n"
            for path, content in list(state["module_context"].items())[:3]:
                context_text += f"\n### {path}\n```\n{content}\n```"

        if state.get("full_repo_context"):
            context_text += "\n## Repository Context\n"
            for path, content in list(state["full_repo_context"].items())[:3]:
                context_text += f"\n### {path}\n```\n{content[:500]}\n```"

        # Comprehensive review prompt
        prompt = f"""You are an expert Terraform architect performing a comprehensive review.

## Terraform Plans
{plans_text}

{context_text}

## Review Aspects

Analyze the plans for:

1. **Security Risks**: Open security groups (0.0.0.0/0), public S3 buckets, overly permissive IAM
2. **Cost Implications**: Expensive instance types, new high-cost resources, scaling changes
3. **Best Practices**: Proper tagging, naming conventions, lifecycle rules, backup configs
4. **Pattern Drift**: Deviations from established patterns in the codebase
5. **Lifecycle Management**: Resources with proper create-before-destroy or destroy-then-create

{get_terraform_reviewer_system_prompt()}"""

        # Call LLM
        message = llm.invoke(prompt)
        response_text = message.content

        # Parse JSON response
        try:
            json_start = response_text.find("{")
            json_end = response_text.rfind("}") + 1

            if json_start >= 0 and json_end > json_start:
                json_str = response_text[json_start:json_end]
                response_data = json.loads(json_str)
                findings = response_data.get("findings", [])
                needs_more_context = response_data.get("needs_more_context", False)
            else:
                logger.warning("No JSON found in LLM response")
                findings = []
                needs_more_context = False

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM response as JSON: {e}")
            findings = []
            needs_more_context = False

        logger.info(
            f"Comprehensive review complete: {len(findings)} issues, "
            f"needs_more_context={needs_more_context}"
        )

        return {
            "findings": findings,
            "needs_more_context": needs_more_context,
            "messages": [
                AIMessage(
                    content=f"Comprehensive review: {len(findings)} issues found"
                )
            ],
        }

    except Exception as e:
        logger.error(f"Error in comprehensive review: {e}")
        return {
            "findings": [],
            "needs_more_context": False,
            "messages": [AIMessage(content=f"Error in comprehensive review: {e}")],
        }
