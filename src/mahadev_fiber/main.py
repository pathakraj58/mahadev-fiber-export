"""FastAPI application entry point."""
from typing import Annotated
from uuid import UUID
import psycopg
from fastapi import Depends, FastAPI, HTTPException, status
from mahadev_fiber.config import Settings, get_settings
from mahadev_fiber.database import get_connection
from mahadev_fiber.schemas import LeadAccepted, LeadCreate
from mahadev_fiber.security import require_api_token

app = FastAPI(title="Mahadev Fiber Trade Intelligence API", version="0.1.0", description="Secure intake and evidence storage for trade intelligence leads.")

@app.get("/health/live", tags=["health"])
def live() -> dict[str, str]:
    """Liveness probe; no external service required."""
    return {"status": "ok"}

@app.get("/health/ready", tags=["health"])
def ready(settings: Annotated[Settings, Depends(get_settings)]) -> dict[str, str]:
    """Readiness probe that verifies database connectivity."""
    if settings.database_url is None:
        raise HTTPException(status_code=503, detail="Database is not configured")
    try:
        with psycopg.connect(settings.database_url.get_secret_value()) as connection:
            connection.execute("SELECT 1")
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc
    return {"status": "ready", "database": "connected"}

@app.post("/api/v1/leads", response_model=LeadAccepted, status_code=status.HTTP_201_CREATED, tags=["leads"], dependencies=[Depends(require_api_token)])
def create_lead(payload: LeadCreate) -> LeadAccepted:
    """Persist a sourced lead; it is never marked verified automatically."""
    try:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute("""INSERT INTO companies (legal_name, country_code, website, company_type, verification_status)
                    VALUES (%s, %s, %s, %s, 'review_required')
                    ON CONFLICT ((lower(legal_name)), (coalesce(country_code, '')))
                    DO UPDATE SET
                        website = COALESCE(EXCLUDED.website, companies.website),
                        company_type = EXCLUDED.company_type,
                        verification_status = CASE
                            WHEN companies.verification_status = 'verified' THEN 'verified'
                            ELSE 'review_required'
                        END,
                        updated_at = now()
                    RETURNING id""", (payload.company_name, payload.country_code, str(payload.website) if payload.website else None, payload.lead_type.value))
                company_id = cursor.fetchone()[0]
                cursor.execute("""INSERT INTO leads (company_id, lead_type, product_or_service, target_country, requirement, quantity, quantity_unit, status)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, 'review_required') RETURNING id""", (company_id, payload.lead_type.value, payload.product_or_service, payload.country_code, payload.requirement, payload.quantity, payload.quantity_unit))
                lead_id = cursor.fetchone()[0]
                cursor.execute("""INSERT INTO evidence (company_id, lead_id, source_url, source_type, claim)
                    VALUES (%s, %s, %s, 'submitted_source', %s)""", (company_id, lead_id, str(payload.source_url), payload.source_note or "Lead submitted with source URL"))
            connection.commit()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Could not store lead") from exc
    return LeadAccepted(company_id=str(UUID(str(company_id))), lead_id=str(UUID(str(lead_id))))

@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    """Service identity endpoint."""
    return {"service": "mahadev-fiber-api", "docs": "/docs"}
