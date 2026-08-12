# Atlantis Terraform Plan Reviewer - Agentic AI

An AI-powered Terraform plan reviewer that analyzes Atlantis plan comments in GitHub PRs using LangGraph and Ollama, providing comprehensive infrastructure review with dangerous deletion detection, security analysis, cost implications, best practices, and pattern drift detection.

## Problem Statement

Terraform infrastructure changes in large teams require careful review to prevent:
- **Dangerous deletions** without proper lifecycle management (data loss risk)
- **Security risks** like open S3 buckets, overly permissive IAM policies, public resources
- **Cost implications** from expensive resource changes or new high-cost deployments
- **Compliance violations** and pattern drift from established practices
- **Plan misalignment** where infrastructure changes don't match code modifications

Current manual review processes are error-prone and time-consuming, especially when coordinating with Atlantis automation and GitHub workflows.

## Solution Architecture

This project implements an agentic AI workflow using:

1. **LangGraph State Machine**: Multi-stage analysis pipeline with conditional routing for progressive context escalation
2. **Ollama Local LLM**: Configurable local model inference (default: Qwen) with deterministic low temperature (0.2) for consistency
3. **Progressive Context Fetching**: 3-tier escalation pattern (diff-only → module context → full repo) to balance performance with analysis accuracy
4. **Structured Output**: All LLM calls constrained to JSON schema for reliable parsing and deterministic results
5. **GitHub Integration**: Seamless PR comment fetching, diff analysis, and review posting via GitHub API

## Key Features

### Multi-Aspect Analysis

1. **Dangerous Deletion Detection**
   - Identifies resource deletions without create-before-destroy or destroy-then-create pairing
   - Flags potential data loss risks
   - Severity: HIGH

2. **Plan-Diff Alignment Verification**
   - Compares Terraform plan changes against code modifications
   - Detects unexpected infrastructure changes
   - Flags resource changes that don't align with code
   - Sets `needs_more_context` flag when uncertain

3. **Security Risk Analysis**
   - Open security groups (0.0.0.0/0)
   - Public S3 buckets and other public resources
   - Overly permissive IAM policies
   - Severity: HIGH/MEDIUM

4. **Cost Impact Assessment**
   - Identifies expensive instance type changes
   - Flags new high-cost resources
   - Analyzes scaling implications
   - Severity: MEDIUM/LOW

5. **Best Practice Review**
   - Proper resource tagging and naming conventions
   - Lifecycle rule configuration
   - Backup and disaster recovery setup
   - Severity: LOW/MEDIUM

6. **Pattern Drift Detection**
   - Compares infrastructure patterns against established codebase conventions
   - Identifies deviations from approved patterns
   - Severity: MEDIUM/LOW

### Progressive Context Escalation

The system uses a 3-level context strategy to balance performance with accuracy:

**Level 1: Diff-Only** (Fast, ~30 seconds)
- PR file diff only
- Suitable for simple changes, straightforward resources

**Level 2: Module Context** (Medium, ~60 seconds)
- PR diff + referenced Terraform modules
- Triggered when LLM signals `needs_more_context=true` at diff level
- Improves accuracy for module-based infrastructure

**Level 3: Full Repository** (Comprehensive, ~120 seconds)
- All Terraform files in repository
- Triggered when LLM signals `needs_more_context=true` at module level
- Maximum accuracy for complex multi-project setups

Context escalation is **automatic** - if the LLM indicates uncertainty, the system fetches more context and re-analyzes.

## Project Structure

```
.
├── src/terraform_reviewer/
│   ├── __init__.py                 # Package metadata
│   ├── config.py                   # Pydantic settings with validation
│   ├── state.py                    # LangGraph state schema (TypedDict)
│   ├── graph.py                    # LangGraph workflow builder
│   ├── cli.py                      # Click CLI entry point
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── github_client.py        # GitHub API client with retry logic
│   │   └── llm_client.py           # Ollama initialization & prompts
│   └── nodes/
│       ├── __init__.py
│       ├── github_fetcher.py       # Atlantis comment fetching & plan parsing
│       ├── context_fetcher.py      # Diff, module, and repo context fetching
│       ├── analysis.py             # LLM analysis nodes (deletion, diff, comprehensive)
│       └── output.py               # Review markdown generation & posting
├── tests/
│   ├── unit/
│   │   ├── test_config.py          # Configuration validation tests
│   │   ├── test_github_client.py   # GitHub API client tests
│   │   ├── test_llm_client.py      # LLM initialization tests
│   │   └── test_state.py           # State schema and reducers tests
│   ├── nodes/
│   │   ├── test_github_fetcher.py
│   │   ├── test_analysis.py
│   │   └── test_output.py
│   └── integration/
│       └── test_workflow.py        # End-to-end workflow tests
├── .env.example                    # Configuration template
├── pyproject.toml                  # Project dependencies & configuration
└── README.md                       # This file
```

## Installation

### Prerequisites

- **Python 3.11+**
- **Ollama** (installed locally, running on port 11434)
- **GitHub Token** (personal access token with repo read/write access)

### Setup

1. **Clone repository**
   ```bash
   git clone <repo>
   cd atlantis-terraform-plan-reviewer-agentic-ai
   ```

2. **Install dependencies**
   ```bash
   pip install -e .
   ```

3. **Configure environment**
   ```bash
   cp .env.example .env
   # Edit .env with your GitHub token and Ollama settings
   ```

4. **Verify setup**
   ```bash
   terraform-reviewer config-test
   ```

## Configuration

Create a `.env` file based on `.env.example`:

```bash
# GitHub API
GITHUB_TOKEN=ghp_xxxxxxxxxxxx                    # Required
GITHUB_BASE_URL=https://api.github.com           # Optional

# Ollama LLM
OLLAMA_URL=http://localhost:11434                # Default
MODEL_NAME=qwen                                  # Default model name
TEMPERATURE=0.2                                  # Low temperature for consistency

# Atlantis
ATLANTIS_USERNAME=atlantis                       # Filter comments by this user

# Review
REQUIRE_APPROVAL=false                           # Require manual approval before posting

# Database (optional)
DATABASE_URL=                                    # PostgreSQL URL for state persistence

# Logging
LOG_LEVEL=INFO                                   # DEBUG, INFO, WARNING, ERROR, CRITICAL
VERBOSE=false                                    # Enable verbose output
```

### Configuration Validation

- **Temperature**: Must be 0.0-1.0 (default 0.2 for consistency)
- **Log Level**: Must be valid Python logging level
- **GitHub Token**: Required, validated on first use
- **Ollama URL**: Validated on config-test command

## Usage

### Review a Terraform Plan

```bash
# Basic review
terraform-reviewer review "https://github.com/owner/repo/pull/123"

# Review with auto-approval (skip manual confirmation)
terraform-reviewer review "https://github.com/owner/repo/pull/123" --approve

# Verbose logging for debugging
terraform-reviewer review "https://github.com/owner/repo/pull/123" --verbose
```

### Test Configuration

```bash
# Quick test
terraform-reviewer config-test

# Verbose output
terraform-reviewer config-test --verbose
```

## Workflow Steps

The LangGraph workflow executes the following steps:

```
1. START
   ↓
2. fetch_atlantis_comments (GitHub API)
   ↓
3. parse_terraform_plans (Extract plans from Atlantis format)
   ↓
4. fetch_diff_context (Get PR files & diff)
   ↓
5. [Parallel Analysis]
   ├→ analyze_deletions (LLM: detect dangerous deletions)
   └→ compare_plan_to_diff (LLM: verify alignment)
   ↓
6. [Conditional Routing]
   ├→ If needs_more_context and context_level="diff"
   │  ├→ fetch_module_context (escalate)
   │  └→ If still needs_more_context
   │     └→ fetch_full_repo_context (final escalation)
   └→ Otherwise
      └→ comprehensive_review (LLM: multi-aspect analysis)
   ↓
7. comprehensive_review (LLM: security, cost, best practices, drift)
   ↓
8. generate_review_markdown (Aggregate findings into markdown)
   ↓
9. [Optional Manual Approval]
   └→ If REQUIRE_APPROVAL=true, prompt user
   ↓
10. post_review_comment (GitHub API: post comment to PR)
    ↓
11. END
```

### Recursion Limit

Graph is compiled with `recursion_limit=25` to prevent infinite loops:
- Each node execution counts toward limit
- Maximum 25 node invocations per review
- Prevents runaway AI loops

## LLM Prompts

All LLM interactions use structured prompts with JSON-constrained outputs:

### Terraform Reviewer System Prompt

All analysis uses a consistent system prompt defining:
- Review responsibilities (dangerous deletions, plan-diff alignment, security, cost, best practices, pattern drift)
- JSON response schema with findings array
- Severity levels (high/medium/low)
- Finding types (unpaired_deletion, plan_diff_mismatch, security_risk, cost_implication, best_practice, pattern_drift)

### Prompt Temperature

Low temperature (0.2) ensures:
- Consistent outputs across runs
- Deterministic analysis results
- Reduced hallucination and speculation
- Reliable test results

## State Management

### LangGraph State Schema

The `ReviewerState` TypedDict accumulates analysis results:

```python
{
    # PR Metadata
    pr_url: str
    pr_number: int
    repo_owner: str
    repo_name: str
    
    # Accumulated Results
    atlantis_comments: list[str]  # Operator.add reducer
    findings: list[dict]           # Operator.add reducer
    messages: list[BaseMessage]    # add_messages reducer
    
    # Context Tracking
    context_level: Literal["diff", "modules", "full"]
    needs_more_context: bool
    module_context: dict | None
    full_repo_context: dict | None
    
    # Analysis Data
    terraform_plans: list[dict]
    code_diff: str | None
    changed_files: list[str]
    
    # Output
    review_markdown: str | None
}
```

### Reducers

- **`operator.add`** for lists: Accumulates atlantis_comments and findings
- **`add_messages`** from LangChain: Maintains message history for context

## Testing

### Unit Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src/terraform_reviewer --cov-report=html

# Run specific test file
pytest tests/unit/test_config.py

# Run with verbose output
pytest -v
```

### Test Coverage

Minimum coverage: **90%**
- 100% for routing logic (conditional edges)
- 100% for configuration validation
- 90%+ for all node functions
- 90%+ for tools

### Test Categories

1. **Unit Tests** (`tests/unit/`)
   - Configuration loading and validation
   - GitHub client API calls (mocked)
   - LLM client initialization
   - State schema and reducers
   - Individual node logic

2. **Node Tests** (`tests/nodes/`)
   - Comment fetching and plan parsing
   - Context fetching logic
   - Analysis node JSON parsing
   - Output generation

3. **Integration Tests** (`tests/integration/`)
   - End-to-end workflow execution
   - Conditional routing paths
   - Context escalation logic
   - GitHub API integration (with fixtures)

## Development

### Project Commands

```bash
# Install in development mode
pip install -e ".[dev]"

# Format code
black src/ tests/

# Lint
ruff check src/ tests/

# Type check
mypy src/

# Run pre-commit hooks
pre-commit run --all-files
```

### Key Modules

- **`config.py`**: Pydantic-based configuration system with validation
- **`state.py`**: State schema with TypedDict and custom reducers
- **`graph.py`**: LangGraph workflow builder with conditional routing
- **`tools/github_client.py`**: GitHub API wrapper with pagination and retry logic
- **`tools/llm_client.py`**: Ollama LLM initialization with prompts
- **`nodes/`**: Analysis pipeline stages (ingestion, context, analysis, output)

## Future Improvements

### Short-term

1. **Human Approval Workflow**: Interrupt before posting for manual review
2. **Database Checkpointing**: PostgreSQL backend for production state persistence
3. **Async LLM Calls**: Parallel node execution for faster analysis
4. **Cost Estimation**: Integration with Terraform cost estimation APIs
5. **Multiple Models**: Support for different Ollama models and configurations

### Medium-term

1. **Custom Rules Engine**: YAML-based rules for org-specific checks
2. **Compliance Scanning**: Integration with policy-as-code frameworks (Sentinel, OPA)
3. **Slack Integration**: Post reviews to Slack channels
4. **Metrics and Reporting**: Dashboard for review metrics over time
5. **ML-based Routing**: Learn which context levels are needed per project type

### Long-term

1. **Distributed Processing**: Queue-based architecture for high-volume reviews
2. **Multi-cloud Support**: Azure Terraform, CloudFormation, etc.
3. **Fine-tuned Models**: Custom Ollama model trained on organization patterns
4. **Interactive Approval UI**: Web-based review dashboard with interactive findings
5. **Terraform Automation**: Auto-fix common issues in PRs

## Architecture Decisions

### Why LangGraph?

- **State Management**: Automatic state persistence across nodes
- **Routing**: Conditional edges for context escalation
- **Checkpointing**: Built-in support for interrupts and resumption
- **Recursion Limits**: Protection against infinite loops
- **Composability**: Easy to add new analysis stages

### Why Ollama?

- **Local Execution**: No external API calls, privacy-preserving
- **Cost**: No per-request charges
- **Latency**: Optimized for local inference
- **Customization**: Can fine-tune models for specific patterns
- **Offline Support**: Works without internet connection

### Why Progressive Context?

- **Performance**: Fast analysis for simple changes
- **Accuracy**: Additional context when needed
- **Cost**: Minimal token usage
- **Flexibility**: Balances speed vs. accuracy per PR

### Why Low Temperature?

- **Consistency**: Same PR analyzed multiple times yields same results
- **Determinism**: Testable and reproducible
- **Safety**: Reduced hallucinations about infrastructure
- **Reliability**: Predictable findings for automation

## Limitations and Constraints

1. **Local Ollama Requirement**: Must have Ollama running locally
2. **Model Size**: Larger models require more memory
3. **GitHub PR Format**: Assumes Atlantis comment format from Atlantis v0.19+
4. **Terraform Version**: Analyzes plan format from Terraform 1.0+
5. **Context Size**: Full repo context limited to 100KB to prevent token overflow
6. **Recursion Limit**: Maximum 25 node invocations per review

## Troubleshooting

### Ollama Connection Error

```bash
# Check Ollama is running
curl http://localhost:11434/api/tags

# Start Ollama
ollama serve
```

### GitHub Token Error

```bash
# Verify token has proper scopes
# Token requires: repo (full), read:user

# Check token in .env
cat .env | grep GITHUB_TOKEN
```

### LLM Returns Non-JSON

```bash
# Check LLM response
terraform-reviewer review <url> --verbose

# Verify model is loaded
ollama pull qwen
```

### Out of Memory

```bash
# Reduce model size or context size in config
MODEL_NAME=llama2  # Smaller model
# Or disable full_repo_context
```

## License

MIT

## Contributing

Contributions welcome! Please:
1. Fork repository
2. Create feature branch
3. Add tests for new functionality
4. Ensure 90%+ coverage
5. Submit pull request

## Support

- **Issues**: GitHub Issues
- **Discussions**: GitHub Discussions
- **Documentation**: See README.md and code comments
