# Enterprise Agentic AI Platform

An enterprise-oriented multi-agent AI platform built with Python, LangGraph and FastAPI. It orchestrates specialized AI agents for research, SQL analytics, Python-based data analysis, verification and report generation.

The platform focuses on reliable agent orchestration, controlled tool execution, SQL safety, evaluation-driven development and automated CI quality gates.

## Project Highlights

- Multi-agent orchestration using LangGraph.
- Supervisor-based task routing.
- Specialized research, SQL analyst and Python analyst agents.
- Independent verification of agent outputs.
- Automated report generation.
- SQL validation with SQLGlot.
- Read-only SQL execution with table allowlists and query limits.
- Centralized agent tool permissions.
- Prompt-injection protection utilities.
- Evaluation datasets, metrics and expected-outcome validation.
- Regression-based evaluation release gates.
- Automated GitHub Actions CI pipeline.

## Architecture

```mermaid
flowchart TD
    A[User Request] --> B[FastAPI Application]
    B --> C[Supervisor Agent]

    C --> D[Research Agent]
    C --> E[SQL Analyst Agent]
    C --> F[Python Analyst Agent]

    E --> G[SQL Validation]
    G --> H[Read-Only SQL Tool]

    D --> I[Verification Agent]
    E --> I
    F --> I

    I --> J[Report Generator]
    J --> K[Final Response]

    H --> L[(PostgreSQL)]
    B --> M[(Redis)]

    K --> N[Evaluation Pipeline]
    N --> O[Evaluation Metrics]
    O --> P[Release Gate]
```

## Agent Architecture

| Component | Responsibility |
|---|---|
| SupervisorAgent | Routes tasks to specialized agents |
| ResearchAgent | Handles research-oriented requests |
| SQLAnalystAgent | Generates and validates SQL queries |
| PythonAnalystAgent | Performs data analysis using Python and Pandas |
| VerificationAgent | Independently evaluates specialist-agent results |
| ReportGeneratorAgent | Produces structured workflow reports |

LangGraph coordinates the agent workflow and manages transitions between processing stages.

## Enterprise Security and Governance

### SQL Safety

The SQL validation and execution components implement:

- SQLGlot-based query parsing.
- Single-statement enforcement.
- SELECT-only query validation.
- Explicit table allowlists.
- Rejection of unsafe SQL operations.
- Dedicated read-only database configuration.
- Read-only PostgreSQL transactions.
- Statement execution timeouts.
- Maximum result-row limits.

### Agent Tool Permissions

The platform uses centralized least-privilege tool policies.

Agents receive only explicitly permitted tool access. Verification and report-generation agents have no assigned tools by default.

### Configuration Security

- Environment-based configuration.
- API keys are excluded from source control.
- Separate application and read-only SQL database configurations.
- Mock LLM mode for development and testing.

## Evaluation and Quality Engineering

The evaluation framework includes:

- Reusable evaluation datasets.
- Expected-outcome definitions.
- Workflow execution metrics.
- Case-level evaluation results.
- Evaluation history tracking.
- Minimum-accuracy release gates.
- Regression detection.

### Latest Verified Results

| Metric | Result |
|---|---:|
| Unit and integration tests passed | 345 |
| Skipped tests | 6 |
| Expected-outcome evaluation cases passed | 3/3 |
| Evaluation accuracy | 100% |
| Minimum release-gate accuracy | 80% |
| Release gate | PASSED |

The evaluation accuracy measures expected-outcome matching; it is distinct from the workflow execution completion rate.

## CI/CD Pipeline

GitHub Actions automatically executes:

1. Repository checkout.
2. Python 3.13 environment setup.
3. Installation from pinned dependencies.
4. Ruff lint checks.
5. Complete pytest suite.
6. AI evaluation and release-gate validation.
7. Evaluation-history caching.
8. Evaluation report artifact upload.

**CI status:** Successfully verified on GitHub Actions.

## Technology Stack

| Area | Technology |
|---|---|
| Language | Python 3.13 |
| Agent orchestration | LangGraph |
| API | FastAPI |
| Data validation | Pydantic |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Vector database support | pgvector |
| Cache | Redis |
| SQL parsing and validation | SQLGlot |
| Data analysis | Pandas, NumPy |
| LLM integration | OpenAI-compatible integration and mock client |
| Database migrations | Alembic |
| Testing | Pytest |
| Code quality | Ruff |
| CI/CD | GitHub Actions |

## Project Structure

```text
enterprise-agentic-ai-platform/
│
├── api/
│   ├── routes/
│   └── schemas/
│
├── configs/
├── data/
├── docs/
├── infra/
├── migrations/
│
├── scripts/
│   ├── run_evaluation.py
│   ├── create_tables.py
│   └── create_sample_execution.py
│
├── src/
│   ├── agents/
│   ├── database/
│   ├── evaluation/
│   ├── llm/
│   ├── orchestration/
│   ├── security/
│   └── tools/
│
├── tests/
├── reports/
├── requirements.lock.txt
├── pyproject.toml
└── README.md
```

## Local Setup — Windows

### Prerequisites

- Python 3.13
- Git
- PostgreSQL
- Redis
- PowerShell

### 1. Clone the repository

```powershell
git clone https://github.com/poojapandit1109-boop/enterprise-agentic-ai-platform.git

cd enterprise-agentic-ai-platform
```

### 2. Create a virtual environment

```powershell
py -3.13 -m venv .venv

.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
python -m pip install --upgrade pip

python -m pip install -r requirements.lock.txt
```

### 4. Configure environment variables

```powershell
Copy-Item .env.example .env
```

Update `.env` with your local PostgreSQL and Redis connection settings.

For mock LLM mode:

```env
LLM_PROVIDER=mock
```

An OpenAI API key is not required in mock mode.

### 5. Run the API

```powershell
python -m uvicorn api.main:app --reload
```

API documentation:

- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- Liveness: http://127.0.0.1:8000/health/live
- Readiness: http://127.0.0.1:8000/health/ready

The readiness endpoint checks PostgreSQL and Redis connectivity.

## Running Tests

```powershell
python -m pytest -q
```

## Running Code Quality Checks

```powershell
python -m ruff check .
```

## Running AI Evaluation

```powershell
python -m scripts.run_evaluation `
    --output reports/evaluation-report.json `
    --history reports/evaluation-history.json `
    --min-accuracy 0.80
```

The evaluation command generates a JSON report and applies the configured release gate.

## Roadmap

Potential future enhancements:

- Production-grade retrieval-augmented generation.
- Dynamic agent planning and more advanced supervisor routing.
- Human-in-the-loop approval workflows.
- Expanded observability and tracing integrations.
- MLflow-based experiment tracking.
- Advanced evaluation datasets and benchmarking.
- Production deployment and scalability improvements.

## Engineering Focus

This project demonstrates practical AI platform engineering concepts:

- Agentic workflow orchestration.
- Secure tool integration.
- Read-only data access.
- Evaluation-driven reliability.
- Automated regression prevention.
- CI/CD for AI applications.

**Project Status:** Active development.

**Repository:** https://github.com/poojapandit1109-boop/enterprise-agentic-ai-platform
