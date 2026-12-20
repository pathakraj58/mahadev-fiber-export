"""FastAPI application entry point."""

import os
from pathlib import Path
from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from mahadev_fiber.ai.router import router as ai_router
from mahadev_fiber.config import Settings, get_settings
from mahadev_fiber.database import get_connection
from mahadev_fiber.schemas import LeadAccepted, LeadCreate
from mahadev_fiber.security import require_api_token

app = FastAPI(
    title="Mahadev Fiber Trade Intelligence API",
    version="0.1.0",
    description="Secure intake and evidence storage for trade intelligence leads.",
    docs_url=None,
    redoc_url=None,
)
app.include_router(ai_router)

# On Vercel, files in public/ are served by the CDN, so the dashboard is only mounted
# here for local development (uvicorn). Vercel docs advise against mounting public/.
_PUBLIC_DIR = Path(__file__).resolve().parents[2] / "public"
if not os.environ.get("VERCEL") and (_PUBLIC_DIR / "dashboard").is_dir():
    app.mount(
        "/dashboard",
        StaticFiles(directory=_PUBLIC_DIR / "dashboard", html=True),
        name="dashboard",
    )


@app.get("/docs", include_in_schema=False)
def custom_swagger_ui_html() -> HTMLResponse:
    """Custom Swagger UI with Vercel Web Analytics."""
    html = get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=f"{app.title} - Swagger UI",
        oauth2_redirect_url=app.swagger_ui_oauth2_redirect_url,
        swagger_js_url="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js",
        swagger_css_url="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css",
    )
    # Inject Vercel Analytics script before closing body tag
    analytics_script = '<script defer src="https://cdn.vercel-insights.com/v1/script.js"></script>'
    html_content = html.body.decode("utf-8")
    html_content = html_content.replace("</body>", f"{analytics_script}</body>")
    return HTMLResponse(content=html_content)


@app.get("/redoc", include_in_schema=False)
def custom_redoc_html() -> HTMLResponse:
    """Custom ReDoc with Vercel Web Analytics."""
    html = get_redoc_html(
        openapi_url=app.openapi_url,
        title=f"{app.title} - ReDoc",
        redoc_js_url="https://cdn.jsdelivr.net/npm/redoc@next/bundles/redoc.standalone.js",
    )
    # Inject Vercel Analytics script before closing body tag
    analytics_script = '<script defer src="https://cdn.vercel-insights.com/v1/script.js"></script>'
    html_content = html.body.decode("utf-8")
    html_content = html_content.replace("</body>", f"{analytics_script}</body>")
    return HTMLResponse(content=html_content)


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
        with psycopg.connect(
            settings.database_url.get_secret_value(), prepare_threshold=None
        ) as connection:
            connection.execute("SELECT 1")
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc
    return {"status": "ready", "database": "connected"}


@app.post(
    "/api/v1/leads",
    response_model=LeadAccepted,
    status_code=status.HTTP_201_CREATED,
    tags=["leads"],
    dependencies=[Depends(require_api_token)],
)
def create_lead(payload: LeadCreate) -> LeadAccepted:
    """Persist a sourced lead; it is never marked verified automatically."""
    try:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """INSERT INTO companies (legal_name, country_code, website, company_type, verification_status)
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
                    RETURNING id""",
                    (
                        payload.company_name,
                        payload.country_code,
                        str(payload.website) if payload.website else None,
                        payload.lead_type.value,
                    ),
                )
                company_row = cursor.fetchone()
                if company_row is None:
                    raise HTTPException(status_code=503, detail="Could not create or find company")
                company_id = company_row[0]

                cursor.execute(
                    """INSERT INTO leads (company_id, lead_type, product_or_service, target_country, requirement, quantity, quantity_unit, status)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, 'review_required') RETURNING id""",
                    (
                        company_id,
                        payload.lead_type.value,
                        payload.product_or_service,
                        payload.country_code,
                        payload.requirement,
                        payload.quantity,
                        payload.quantity_unit,
                    ),
                )
                lead_row = cursor.fetchone()
                if lead_row is None:
                    raise HTTPException(status_code=503, detail="Could not create lead")
                lead_id = lead_row[0]

                cursor.execute(
                    """INSERT INTO evidence (company_id, lead_id, source_url, source_type, claim)
                    VALUES (%s, %s, %s, 'submitted_source', %s)""",
                    (
                        company_id,
                        lead_id,
                        str(payload.source_url),
                        payload.source_note or "Lead submitted with source URL",
                    ),
                )
            connection.commit()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Could not store lead") from exc
    return LeadAccepted(company_id=str(UUID(str(company_id))), lead_id=str(UUID(str(lead_id))))


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    """Service identity endpoint."""
    return {"service": "mahadev-fiber-api", "docs": "/docs", "dashboard": "/dashboard/"}


@app.get("/dashboard", include_in_schema=False)
def dashboard_redirect() -> RedirectResponse:
    """Normalise /dashboard to /dashboard/ so relative asset paths resolve."""
    return RedirectResponse(url="/dashboard/")
