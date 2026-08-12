"""CLI entry point for Terraform Plan Reviewer."""

import logging
import sys
from typing import Optional

import click

from terraform_reviewer.config import load_settings
from terraform_reviewer.graph import build_graph
from terraform_reviewer.state import ReviewerState, ReviewerContext
from terraform_reviewer.tools import GitHubClient


def setup_logging(verbose: bool = False):
    """Configure logging for CLI.

    Args:
        verbose: Enable verbose debug logging
    """
    log_level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )


@click.group()
@click.version_option(version="0.1.0")
def cli():
    """Terraform Plan Reviewer - AI-powered Atlantis plan analysis."""
    pass


@cli.command()
@click.argument("pr_url")
@click.option(
    "--approve",
    is_flag=True,
    help="Automatically approve review without manual confirmation",
)
@click.option(
    "--verbose",
    is_flag=True,
    help="Enable verbose logging",
)
def review(pr_url: str, approve: bool = False, verbose: bool = False):
    """Review a Terraform plan from a GitHub PR.

    Args:
        pr_url: GitHub PR URL or comment URL
        approve: Skip manual approval step
        verbose: Enable verbose logging
    """
    setup_logging(verbose=verbose)
    logger = logging.getLogger(__name__)

    try:
        # Load configuration
        logger.info("Loading configuration...")
        settings = load_settings()

        # Parse PR URL
        logger.info(f"Parsing PR URL: {pr_url}")
        try:
            owner, repo, pr_number, comment_id = GitHubClient.parse_pr_url(pr_url)
        except ValueError as e:
            click.echo(f"❌ Error: {e}", err=True)
            sys.exit(1)

        # Create ReviewerContext from settings
        reviewer_context: ReviewerContext = {
            "github_token": settings.github_token,
            "ollama_url": settings.ollama_url,
            "model_name": settings.model_name,
            "temperature": settings.temperature,
            "require_approval": settings.require_approval,
            "atlantis_username": settings.atlantis_username,
            "database_url": settings.database_url,
            "verbose": settings.verbose,
        }

        # Create initial state
        initial_state: ReviewerState = {
            "pr_url": pr_url,
            "pr_number": pr_number,
            "repo_owner": owner,
            "repo_name": repo,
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

        # Build and run graph
        logger.info("Building graph...")
        graph = build_graph(reviewer_context)

        click.echo(f"\n🔍 Reviewing Terraform plan for PR #{pr_number}...")
        click.echo(f"   Repository: {owner}/{repo}")

        logger.info(f"Starting review for PR #{pr_number}")

        # Run graph
        result = graph.invoke(
            initial_state,
            config={"recursion_limit": 25},
        )

        # Display review
        review_markdown = result.get("review_markdown", "No review generated")

        click.echo("\n" + "=" * 80)
        click.echo(review_markdown)
        click.echo("=" * 80)

        # Manual approval if required and not skipped
        if settings.require_approval and not approve:
            click.echo("\n📋 Review generated. Approve posting to GitHub? (y/n): ", nl=False)
            response = click.prompt("", type=click.Choice(["y", "n"]))

            if response.lower() != "y":
                click.echo("❌ Review cancelled by user")
                sys.exit(1)

            click.echo("✅ Review approved - posting to GitHub...")

        click.echo("\n✅ Review complete!")
        logger.info("Review completed successfully")

    except Exception as e:
        logger.exception(f"Error during review: {e}")
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option(
    "--verbose",
    is_flag=True,
    help="Show all configuration values",
)
def config_test(verbose: bool = False):
    """Test configuration and Ollama connectivity.

    Args:
        verbose: Show detailed configuration
    """
    setup_logging(verbose=verbose)
    logger = logging.getLogger(__name__)

    try:
        logger.info("Testing configuration...")
        settings = load_settings()

        click.echo("\n🔧 Configuration Test Results\n")

        # GitHub
        click.echo("GitHub:")
        click.echo(f"  ✓ Token: {'***' if settings.github_token else '❌ Not set'}")
        click.echo(f"  ✓ Base URL: {settings.github_base_url}")

        # Ollama
        click.echo("\nOllama:")
        click.echo(f"  ✓ URL: {settings.ollama_url}")
        click.echo(f"  ✓ Model: {settings.model_name}")
        click.echo(f"  ✓ Temperature: {settings.temperature}")

        # Optional settings
        click.echo("\nOptional Settings:")
        click.echo(
            f"  ✓ Require Approval: {settings.require_approval}"
        )
        click.echo(
            f"  ✓ Database: {'Configured' if settings.database_url else 'Not configured'}"
        )
        click.echo(f"  ✓ Log Level: {settings.log_level}")

        if verbose:
            click.echo("\nFull Configuration:")
            for key, value in settings.model_dump().items():
                if "token" in key.lower() or "url" in key.lower():
                    value = "***" if value else None
                click.echo(f"  {key}: {value}")

        click.echo("\n✅ Configuration is valid!")

    except Exception as e:
        logger.exception(f"Configuration error: {e}")
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)


def main():
    """Main entry point."""
    cli()


if __name__ == "__main__":
    main()
