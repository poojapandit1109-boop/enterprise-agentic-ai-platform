# Production Deployment Architecture

## 1. Purpose and scope

This document describes a production-oriented deployment architecture for the
Enterprise Agentic AI Platform.

The architecture is based on the repository's current implementation:
- FastAPI application exposed through `api.main:app`.
- LangGraph-based multi-agent orchestration.
- PostgreSQL accessed through SQLAlchemy.
- Redis connectivity through the Redis Python client.
- Environment-based configuration using Pydantic Settings.
- Alembic database migrations.
- GitHub Actions CI with Ruff, pytest, and evaluation gates.

This document distinguishes existing capabilities from recommended production
deployment practices. It does not imply that cloud infrastructure, automated
deployment, distributed workers, or production observability have already
been implemented.

## 2. High-level architecture

```mermaid
flowchart TB
    U[API Client] --> EDGE[HTTPS Ingress / Load Balancer]
    EDGE --> API[FastAPI Application]
    API --> GRAPH[LangGraph Supervisor and Agents]
    API --> PG[(Managed PostgreSQL)]
    API --> REDIS[(Managed Redis)]
    GRAPH --> PG
    GRAPH --> LLM[Configured LLM Provider]
    CI[GitHub Actions CI] --> ART[Validated Build Artifact]
    ART --> DEPLOY[Deployment Pipeline]
    DEPLOY --> API
    MIG[Alembic Migration Release Job] --> PG
    MON[Logs and Monitoring] -.-> API
    MON -.-> PG
    MON -.-> REDIS
```

### Main components

| Component | Responsibility | Deployment recommendation |
|---|---|---|
| HTTPS ingress | TLS termination and routing | Managed load balancer or ingress |
| FastAPI | REST API and request handling | Container or managed Python application |
| LangGraph | Agent orchestration | Run within the API process initially |
| PostgreSQL | Application and execution data | Managed PostgreSQL with backups |
| Redis | Redis connectivity and supporting infrastructure | Managed Redis with authentication and TLS |
| Alembic | Database schema migrations | Dedicated release step |
| GitHub Actions | Quality checks and evaluation | Existing CI; add deployment after release gates |
| Monitoring | Application and infrastructure visibility | Centralized logs, metrics, and alerting |

The current repository does not establish a separate background-worker
deployment or a distributed LangGraph execution service. Keep the initial
deployment aligned with the existing synchronous application architecture.
Introduce workers only when an actual asynchronous processing requirement and
implementation exist.

## 3. Application deployment

### Application entry point

The FastAPI application is defined in `api/main.py`.

Use the following ASGI application reference:

```powershell
api.main:app
```

A production process can be started with Uvicorn:

```powershell
python -m uvicorn api.main:app --host 0.0.0.0 --port 8000
```

For a production deployment:
- Set `DEBUG=false`.
- Use HTTPS at the ingress or load balancer.
- Keep application instances stateless where practical.
- Store persistent application data in PostgreSQL, not local instance files.
- Keep secrets outside source control and deployment artifacts.
- Configure process count and database connection limits together.
- Use graceful shutdown and an appropriate request timeout.
- Pin and install dependencies from `requirements.lock.txt`.

The repository currently creates its FastAPI application at module import time.
It does not currently define explicit FastAPI lifespan hooks. Add lifecycle
management only when there is a concrete resource initialization or cleanup
requirement.

### API documentation endpoints

The current application exposes:
- `/docs`
- `/redoc`

For production, restrict these endpoints through application configuration
or ingress access controls if public API documentation is not intended.

## 4. PostgreSQL architecture

The application database is configured using `DATABASE_URL`.

The SQLAlchemy engine currently uses:
- `pool_pre_ping=True`
- `pool_size=5`
- `max_overflow=10`
- SQL statement echo controlled by `DEBUG`

### Production recommendations

Use a managed PostgreSQL service with:
- Automated backups and point-in-time recovery where supported.
- Encryption in transit and at rest.
- Private network access where available.
- Restricted inbound network rules.
- A dedicated application database user.
- A separate least-privilege SQL execution account for read-only analytics.
- Connection and storage monitoring.

Do not expose PostgreSQL directly to the public internet.

### Connection capacity

The configured SQLAlchemy pool permits up to 15 connections per application
process under the current pool settings (5 pooled connections plus 10 overflow).

Plan the database connection budget using:

`maximum application connections = application processes x 15`

Include migration jobs, administrative sessions, and other services in the
database's total connection budget. Adjust pool settings and process counts
to remain below the database connection limit.

### Migrations

Use Alembic to apply schema changes as a controlled release operation:

```powershell
python -m alembic upgrade head
```

Recommended release sequence:
1. Back up or confirm recoverability of the database.
2. Run migrations using a deployment identity with schema-change privileges.
3. Deploy the application version compatible with the migrated schema.
4. Verify readiness and key API operations.

Do not run schema migrations independently from every application replica.
Use one controlled migration job per release.

## 5. Redis architecture

The application reads Redis configuration from `REDIS_URL`.

The current Redis client is created in `src/database/redis_client.py`, and the
readiness endpoint checks connectivity with `PING`.

Production recommendations:
- Use a managed Redis service.
- Require authentication and TLS where supported.
- Restrict network access to application workloads.
- Monitor memory, connections, latency, and availability.
- Define an appropriate persistence and eviction policy for the actual data
  stored by the application.
- Avoid placing credentials in source code or logs.

The current code verifies Redis connectivity. This document does not assume
that Redis is already being used as a task queue, distributed cache, or
LangGraph checkpoint store.

## 6. Environment configuration and secrets

Configuration is centralized in `src/config.py` using Pydantic Settings.
Environment variable names are case-insensitive, and the application also
supports a local `.env` file.

The following settings are relevant to deployment:

| Variable | Purpose | Production guidance |
|---|---|---|
| `APP_NAME` | Application name | Set an appropriate service name |
| `APP_ENV` | Runtime environment | Set to `production` |
| `DEBUG` | Debug behavior and SQL echo | Set to `false` |
| `LLM_PROVIDER` | LLM provider selection | Use `mock` for mock mode; configure a supported provider for live inference |
| `DATABASE_URL` | Application PostgreSQL connection | Inject securely at runtime |
| `SQL_READONLY_DATABASE_URL` | Dedicated read-only SQL connection | Use a least-privilege database identity |
| `REDIS_URL` | Redis connection | Inject securely at runtime |
| `OPENAI_API_KEY` | API credential when using the OpenAI provider | Supply only when required |
| `OPENAI_MODEL` | Model selection in the example environment | Confirm it is supported by the configured provider |
| `LANGFUSE_PUBLIC_KEY` | Optional Langfuse public key | Configure only when using Langfuse |
| `LANGFUSE_SECRET_KEY` | Optional Langfuse secret | Store in a secret manager |
| `LANGFUSE_HOST` | Optional Langfuse endpoint | Configure only when using Langfuse |

`DATABASE_URL` and `REDIS_URL` are required by the current Settings model.
`SQL_READONLY_DATABASE_URL` and the observability settings have defaults.

### Secret-management rules

- Never commit `.env` or production credentials.
- Use the hosting platform's secret manager or protected environment variables.
- Use separate credentials for development, testing, and production.
- Rotate credentials periodically and after suspected exposure.
- Do not print connection strings, API keys, or secret values in logs.
- Restrict access to production secrets to the deployment identities and
  services that need them.

The repository's `.env.example` is a local configuration template, not a
production secret store.

## 7. Health checks and availability

The current API implements two health endpoints in `api/routes/health.py`.

| Endpoint | Current behavior | Intended use |
|---|---|---|
| `/health/live` | Returns `{"status": "ok"}` when the API handler responds | Liveness probe |
| `/health/ready` | Checks PostgreSQL and Redis connectivity | Readiness probe |

The readiness endpoint returns:
- HTTP 200 when PostgreSQL and Redis are reachable.
- HTTP 503 when either dependency check fails.

### Orchestrator configuration

Configure the platform's liveness probe against `/health/live` and its
readiness probe against `/health/ready`.

Use conservative probe intervals and failure thresholds to avoid unnecessary
restarts during temporary dependency interruptions.

The current readiness endpoint performs dependency checks on each request.
Monitor its latency and database/Redis connection usage under load.

## 8. Security architecture

Production deployment should preserve the security controls implemented in
the application and add infrastructure-level protections.

### Network and identity

- Serve API traffic over HTTPS.
- Restrict database and Redis access to trusted application networks.
- Use separate service identities and least-privilege credentials.
- Keep administrative access separate from application access.
- Apply ingress rate limits and request-size limits appropriate to the API.

### SQL execution

Preserve the existing read-only SQL safeguards:
- SQL validation using SQLGlot.
- Single-statement and SELECT-only restrictions.
- Table allowlists and bounded query execution.
- Read-only database credentials.
- Read-only transaction execution.
- Statement timeout and row limits.

Never use the application's general database credentials for unrestricted
user-generated SQL execution.

### Application configuration

- Disable debug mode in production.
- Restrict API documentation endpoints if required.
- Keep secrets out of logs and error responses.
- Review CORS and authentication policies before exposing the API publicly.
- Apply dependency updates through reviewed and tested changes.

## 9. Logging, monitoring, and observability

The production environment should collect structured application logs and
infrastructure metrics.

Recommended application signals:
- Request count, latency, and error rate.
- API readiness failures.
- Agent execution duration and failure rate.
- Verification failures and rejected outputs.
- SQL execution errors and timeout events.
- PostgreSQL pool utilization.
- Redis availability and latency.

Recommended infrastructure signals:
- CPU and memory utilization.
- Application replica restarts.
- PostgreSQL connection count, storage, and backup status.
- Redis memory and connection utilization.
- Ingress response codes and latency.

Use request or correlation identifiers to connect API requests with relevant
agent execution logs. Avoid logging prompts, secrets, personal data, or
sensitive query results unless an approved data-handling policy permits it.

The settings model includes optional Langfuse configuration fields. Their
presence does not by itself establish that production tracing or dashboards
are configured; validate instrumentation and integration before relying on
them operationally.

## 10. CI/CD and release process

The repository includes `.github/workflows/ci.yml`.

The current CI workflow:
1. Runs on pushes and pull requests targeting `main`, and manual dispatch.
2. Sets up Python 3.13.
3. Installs dependencies from `requirements.lock.txt`.
4. Runs Ruff checks.
5. Runs the pytest suite.
6. Runs the evaluation pipeline with a minimum accuracy threshold of 0.80.
7. Uploads the evaluation report artifact.

This is a CI quality gate, not a completed production deployment pipeline.

### Recommended release flow

```mermaid
flowchart TD
    DEV[Developer change] --> PR[Pull request]
    PR --> CI[Ruff and pytest]
    CI --> EVAL[Evaluation release gate]
    EVAL --> REVIEW[Code review and merge]
    REVIEW --> BUILD[Build immutable release artifact]
    BUILD --> MIGRATE[Run Alembic migration job]
    MIGRATE --> DEPLOY[Deploy application]
    DEPLOY --> HEALTH[Verify liveness and readiness]
    HEALTH --> SMOKE[Run API smoke tests]
    SMOKE --> RELEASE[Release]
    HEALTH --> ROLLBACK[Rollback if unhealthy]
    SMOKE --> ROLLBACK
```

### Deployment pipeline recommendations

Add a protected deployment workflow that:
- Runs only after required CI checks pass.
- Deploys a reviewed commit or immutable artifact.
- Uses protected environment approvals for production.
- Retrieves secrets from the deployment platform.
- Runs migrations as a single controlled job.
- Deploys the application.
- Checks `/health/live` and `/health/ready`.
- Runs a small set of API smoke tests.
- Retains the previous known-good release for rollback.

The current CI workflow should remain the quality gate. Do not describe deployment
automation as implemented until a deployment workflow and target infrastructure
have actually been added and tested.

## 11. Scaling strategy

Start with a small number of stateless API instances and scale based on measured
CPU, memory, request latency, and throughput.

Before increasing replicas:
- Calculate aggregate SQLAlchemy connection demand.
- Confirm PostgreSQL connection capacity.
- Confirm Redis connection and throughput capacity.
- Measure agent execution latency and external model-provider limits.
- Set resource requests and limits based on observed behavior.

The current agent orchestration is part of the application architecture.
A separate worker tier, queue-based execution, or distributed graph execution
would require additional implementation and testing before deployment.

## 12. Backup, recovery, and rollback

Production operations should include:
- Automated PostgreSQL backups.
- Periodic restore testing.
- Documented recovery objectives.
- A controlled migration and rollback strategy.
- Retention of known-good application artifacts.
- Alerting for failed backups and dependency outages.

Application rollback does not automatically reverse database schema changes.
Prefer backward-compatible migrations and explicitly plan database recovery
for migrations that cannot safely be reversed.

Redis recovery expectations should be based on the actual data stored there.
Do not treat Redis as the authoritative store for durable application records
unless that behavior is deliberately implemented.

## 13. Deployment checklist

### Before deployment

- [ ] CI passes on the release commit.
- [ ] Ruff and pytest pass.
- [ ] Evaluation release gate passes.
- [ ] Production secrets are configured outside source control.
- [ ] `APP_ENV=production` and `DEBUG=false` are set.
- [ ] PostgreSQL and Redis are reachable from the application network.
- [ ] Database credentials follow least-privilege rules.
- [ ] Database backup and migration plan are confirmed.
- [ ] Ingress, TLS, and access policies are configured.
- [ ] Resource and connection limits are reviewed.

### After deployment

- [ ] `/health/live` returns HTTP 200.
- [ ] `/health/ready` returns HTTP 200.
- [ ] API smoke tests pass.
- [ ] Logs and metrics are visible.
- [ ] PostgreSQL and Redis connectivity is stable.
- [ ] No unexpected error-rate or latency increase is observed.
- [ ] Rollback artifact and procedure are available.

## 14. Current implementation versus future deployment work

| Capability | Repository status |
|---|---|
| FastAPI application entry point | Implemented |
| LangGraph agent orchestration | Implemented |
| PostgreSQL SQLAlchemy connection | Implemented |
| Redis client and connectivity check | Implemented |
| Liveness endpoint | Implemented |
| PostgreSQL and Redis readiness checks | Implemented |
| Pydantic environment configuration | Implemented |
| Alembic migrations | Present in repository |
| Ruff, pytest, and evaluation CI | Implemented |
| Managed cloud infrastructure | Deployment decision required |
| Production secret manager integration | Deployment work required |
| Automated production deployment workflow | Not currently implemented |
| Production dashboards and alerting | Deployment/instrumentation work required |
| Separate background worker service | Not currently implemented |
| Distributed LangGraph checkpointing | Not established by current implementation |
| Production backup and restore automation | Infrastructure work required |

## 15. Recommended initial production topology

For the first production release, use a deliberately simple topology:

1. One HTTPS ingress/load balancer.
2. One or more FastAPI application instances running `api.main:app`.
3. One managed PostgreSQL database.
4. One managed Redis instance.
5. One controlled Alembic migration job per release.
6. GitHub Actions for CI and a separately protected deployment workflow.
7. Centralized logs, health monitoring, and database/Redis alerts.

This topology keeps deployment complexity low while preserving the current
application boundaries. Add worker services, distributed orchestration, or
additional infrastructure only when supported by measured requirements and
implemented application behavior.
