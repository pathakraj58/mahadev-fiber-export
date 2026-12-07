# Backend scaffold — Milestone 1

## Scope
This milestone adds a FastAPI service, typed environment configuration, a PostgreSQL connection boundary, authenticated lead intake, smoke tests and CI. It does not provision a database, create provider accounts, deploy the API or activate workflows.

## Local setup
1. Install Python 3.10–3.13 and uv.
2. Copy .env.example to .env and fill in local development values. Never commit .env.
3. Run uv sync --all-groups.
4. Run tests with uv run python tests/run_tests.py.
5. Start locally with uv run uvicorn mahadev_fiber.main:app --app-dir src --reload.
6. Open /docs for the local API schema.

## Configuration
- DATABASE_URL: PostgreSQL connection string; use SSL in hosted environments.
- API_TOKEN: high-entropy bearer token required for write endpoints. The API fails closed if it is missing.
- SERVICE_NAME and ENVIRONMENT: optional deployment labels.

Inject production secrets from the hosting provider's secret manager. The backend does not run schema migrations automatically. Apply database/schema.sql to a secured PostgreSQL database before using lead intake.

## Endpoints
- GET /health/live: process liveness.
- GET /health/ready: verifies PostgreSQL connectivity.
- POST /api/v1/leads: authenticated intake; stores company, lead and submitted source evidence. Records remain unverified and require human review.

## Production gaps
Add rate limiting, request-size limits, structured redacted logging, migration management, backup/restore tests and operational monitoring before public exposure. No email sending or autonomous external contact is implemented.
