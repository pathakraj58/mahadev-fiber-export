"""HTTP routes for the AI Command Centre. All routes require the API bearer token."""
from collections.abc import AsyncIterator
from typing import Annotated, Any

import httpx
from fastapi import APIRouter, Depends, Query

from mahadev_fiber.ai import service
from mahadev_fiber.ai.providers import (
    PERPLEXITY_EFFORTS,
    PROVIDERS,
    check_provider,
    get_key,
    models_for,
)
from mahadev_fiber.ai.schemas import CompareRequest, ResearchRequest, ReviewRequest, SearchRequest
from mahadev_fiber.config import Settings, get_settings
from mahadev_fiber.security import require_api_token

router = APIRouter(prefix="/api/v1/ai", tags=["ai"], dependencies=[Depends(require_api_token)])


async def get_http_client() -> AsyncIterator[httpx.AsyncClient]:
    """Shared outbound HTTP client; tests override this with a mock transport."""
    async with httpx.AsyncClient(follow_redirects=False) as client:
        yield client


SettingsDep = Annotated[Settings, Depends(get_settings)]
ClientDep = Annotated[httpx.AsyncClient, Depends(get_http_client)]


@router.get("/providers")
async def list_providers(
    settings: SettingsDep,
    client: ClientDep,
    check: Annotated[bool, Query(description="Validate keys with free model-list calls")] = False,
) -> dict[str, Any]:
    """Provider catalogue with configuration status. Never returns key values."""
    items = []
    for spec in PROVIDERS.values():
        configured = get_key(spec, settings) is not None
        status, detail = ("configured" if configured else "not_configured"), None
        if check and configured:
            status, detail = await check_provider(client, spec, settings)
        items.append({
            "id": spec.id,
            "label": spec.label,
            "vendor": spec.vendor,
            "configured": configured,
            "status": status,
            "status_detail": detail,
            "models": models_for(spec, settings),
            "default_model": models_for(spec, settings)[0],
            "supports_web_search": spec.supports_web_search,
            "env_vars": list(spec.env_vars),
            "docs_url": spec.docs_url,
            "key_url": spec.key_url,
        })
    return {
        "providers": items,
        "perplexity_research_efforts": list(PERPLEXITY_EFFORTS[:4]),
        "limits": {
            "max_providers_per_request": settings.ai_max_providers_per_request,
            "max_output_tokens": settings.ai_max_output_tokens,
            "timeout_seconds": settings.ai_request_timeout_seconds,
        },
        "persistence": settings.ai_persist_runs and settings.database_url is not None,
    }


@router.post("/compare")
async def compare(req: CompareRequest, settings: SettingsDep, client: ClientDep) -> dict[str, Any]:
    """Send the same prompt to several providers in parallel for side-by-side comparison."""
    return await service.compare(req, client, settings)


@router.post("/review")
async def review(req: ReviewRequest, settings: SettingsDep, client: ClientDep) -> dict[str, Any]:
    """Have AI agents score each other's anonymised answers and build a scoreboard."""
    return await service.review(req, client, settings)


@router.post("/research")
async def research(req: ResearchRequest, settings: SettingsDep, client: ClientDep) -> dict[str, Any]:
    """Perplexity web-grounded research answer with citations."""
    return await service.research(req, client, settings)


@router.post("/search")
async def search(req: SearchRequest, settings: SettingsDep, client: ClientDep) -> dict[str, Any]:
    """Perplexity Search API: ranked web results with snippets and dates."""
    return await service.search(req, client, settings)
