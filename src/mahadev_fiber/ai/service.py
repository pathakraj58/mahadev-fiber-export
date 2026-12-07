"""Multi-provider orchestration: compare, peer review, research, search, audit."""
from __future__ import annotations

import asyncio
import json
import logging
import re
import string
import uuid
from typing import Any

import httpx
import psycopg
from fastapi import HTTPException
from psycopg.types.json import Jsonb

from mahadev_fiber.ai.providers import (
    PROVIDERS,
    ChatCall,
    ProviderResult,
    _error_message,
    call_provider,
    get_key,
    models_for,
)
from mahadev_fiber.ai.schemas import CompareRequest, ResearchRequest, ReviewRequest, SearchRequest
from mahadev_fiber.config import Settings

logger = logging.getLogger(__name__)

TRADE_SAFEGUARDS = (
    "You support Mahadev Fiber's human-approved B2B trade work. Never invent companies, "
    "contacts, shipment history, prices, certifications or trade records. Separate facts "
    "from assumptions, cite sources when you use the web, and state unknowns plainly."
)


def _resolve_model(provider: str, model: str | None, settings: Settings) -> str:
    spec = PROVIDERS[provider]
    allowed = models_for(spec, settings)
    if model is None:
        return allowed[0]
    return model


def _check_limit(count: int, settings: Settings) -> None:
    if count > settings.ai_max_providers_per_request:
        raise HTTPException(
            status_code=422,
            detail=f"At most {settings.ai_max_providers_per_request} providers per request",
        )


async def compare(
    req: CompareRequest, client: httpx.AsyncClient, settings: Settings
) -> dict[str, Any]:
    _check_limit(len(req.targets), settings)
    max_tokens = req.max_output_tokens or settings.ai_max_output_tokens
    system = req.system or TRADE_SAFEGUARDS
    calls = []
    for target in req.targets:
        spec = PROVIDERS[target.provider]
        call = ChatCall(
            prompt=req.prompt,
            model=_resolve_model(target.provider, target.model, settings),
            system=system,
            max_output_tokens=max_tokens,
            web_search=req.web_search and spec.supports_web_search,
        )
        calls.append(call_provider(client, spec, call, settings))
    results: list[ProviderResult] = await asyncio.gather(*calls)
    run_id = str(uuid.uuid4())
    persisted = await persist_runs(run_id, "compare-v1", req.prompt, results, settings)
    return {
        "run_id": run_id,
        "prompt": req.prompt,
        "web_search": req.web_search,
        "results": [r.as_dict() for r in results],
        "persisted": persisted,
        "requires_human_review": True,
    }


REVIEW_SYSTEM = (
    "You are an impartial reviewer comparing anonymous AI answers to the same question for a "
    "B2B trade-intelligence team. Judge factual accuracy, completeness, clarity, use of evidence "
    "and whether the answer invents unverifiable facts. Do not favour any writing style or "
    "length. Reply with JSON only, no prose and no code fences."
)

REVIEW_SCHEMA_HINT = (
    '{"evaluations":[{"label":"A","accuracy":0-10,"completeness":0-10,"clarity":0-10,'
    '"evidence":0-10,"overall":0-10,"strengths":"...","weaknesses":"...",'
    '"factual_concerns":["..."]}],"ranking":["A","B"],"best":"A","summary":"..."}'
)


def _review_prompt(question: str, labelled: list[tuple[str, str]]) -> str:
    blocks = "\n\n".join(f"### Response {label}\n{text}" for label, text in labelled)
    return (
        f"## Original question\n{question}\n\n## Anonymous responses\n{blocks}\n\n"
        f"Score every response listed above. Return exactly this JSON shape:\n{REVIEW_SCHEMA_HINT}"
    )


def extract_json(text: str) -> dict[str, Any] | None:
    """Parse a JSON object from model output that may include fences or prose."""
    cleaned = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    try:
        value = json.loads(cleaned)
        return value if isinstance(value, dict) else None
    except ValueError:
        pass
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        value = json.loads(cleaned[start : end + 1])
        return value if isinstance(value, dict) else None
    except ValueError:
        return None


def _score(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return max(0.0, min(10.0, number))


async def review(req: ReviewRequest, client: httpx.AsyncClient, settings: Settings) -> dict[str, Any]:
    _check_limit(len(req.reviewers), settings)
    labels = list(string.ascii_uppercase[: len(req.responses)])
    by_label = dict(zip(labels, req.responses, strict=True))

    async def run_reviewer(target) -> dict[str, Any]:
        spec = PROVIDERS[target.provider]
        visible = [
            (label, cand.text)
            for label, cand in by_label.items()
            if not (req.exclude_self_review and cand.provider == target.provider)
        ]
        model = _resolve_model(target.provider, target.model, settings)
        if len(visible) < 1:
            return {"reviewer": target.provider, "model": model, "ok": False,
                    "error": "No responses left to review after excluding self-review"}
        call = ChatCall(
            prompt=_review_prompt(req.prompt, visible),
            model=model,
            system=REVIEW_SYSTEM,
            max_output_tokens=settings.ai_max_output_tokens,
        )
        result = await call_provider(client, spec, call, settings)
        entry: dict[str, Any] = {
            "reviewer": spec.id,
            "label": spec.label,
            "model": result.model,
            "ok": result.ok,
            "reviewed_labels": [label for label, _ in visible],
            "latency_ms": result.latency_ms,
            "usage": result.as_dict()["usage"],
            "error": result.error,
        }
        if result.ok:
            parsed = extract_json(result.text)
            if parsed is None:
                entry.update(ok=False, error="Reviewer did not return valid JSON", raw=result.text[:4000])
            else:
                allowed = {label for label, _ in visible}
                evaluations = [
                    e for e in parsed.get("evaluations") or []
                    if isinstance(e, dict) and e.get("label") in allowed
                ]
                entry.update(
                    evaluations=evaluations,
                    ranking=[x for x in parsed.get("ranking") or [] if x in allowed],
                    best=parsed.get("best") if parsed.get("best") in allowed else None,
                    summary=str(parsed.get("summary") or "")[:2000],
                )
        return entry

    reviews = await asyncio.gather(*(run_reviewer(t) for t in req.reviewers))

    scoreboard = []
    for label, cand in by_label.items():
        overall, votes = [], 0
        for rv in reviews:
            for ev in rv.get("evaluations") or []:
                if ev.get("label") == label and _score(ev.get("overall")) is not None:
                    overall.append(_score(ev.get("overall")))
            if rv.get("best") == label:
                votes += 1
        scoreboard.append({
            "label": label,
            "provider": cand.provider,
            "model": cand.model,
            "average_overall": round(sum(overall) / len(overall), 2) if overall else None,
            "review_count": len(overall),
            "best_votes": votes,
        })
    def rank_key(entry: dict[str, Any]) -> tuple[bool, float, int]:
        avg = entry["average_overall"]
        return (avg is None, -float(avg or 0), -int(entry["best_votes"]))

    scoreboard.sort(key=rank_key)

    run_id = req.run_id or str(uuid.uuid4())
    persisted = await persist_review(run_id, req.prompt, reviews, scoreboard, settings)
    return {
        "run_id": run_id,
        "labels": {label: {"provider": c.provider, "model": c.model} for label, c in by_label.items()},
        "reviews": reviews,
        "scoreboard": scoreboard,
        "winner": scoreboard[0] if scoreboard and scoreboard[0]["average_overall"] is not None else None,
        "persisted": persisted,
        "requires_human_review": True,
        "note": "AI peer review is a recommendation, not verification.",
    }


def _require_perplexity(settings: Settings) -> str:
    key = get_key(PROVIDERS["perplexity"], settings)
    if key is None:
        raise HTTPException(status_code=503, detail="Perplexity is not configured: set PERPLEXITY_API_KEY")
    return key


async def research(req: ResearchRequest, client: httpx.AsyncClient, settings: Settings) -> dict[str, Any]:
    _require_perplexity(settings)
    spec = PROVIDERS["perplexity"]
    call = ChatCall(
        prompt=req.query,
        model=req.model or f"effort:{req.effort}",
        system=req.instructions or (None if req.model is None else TRADE_SAFEGUARDS),
        max_output_tokens=req.max_output_tokens or settings.ai_max_output_tokens,
        web_search=req.model is not None,
        effort=None if req.model else req.effort,
    )
    result = await call_provider(client, spec, call, settings)
    run_id = str(uuid.uuid4())
    persisted = await persist_runs(run_id, "research-v1", req.query, [result], settings)
    payload = result.as_dict()
    payload.update(run_id=run_id, mode="model" if req.model else "effort",
                   effort=None if req.model else req.effort, persisted=persisted,
                   requires_human_review=True)
    return payload


async def search(req: SearchRequest, client: httpx.AsyncClient, settings: Settings) -> dict[str, Any]:
    key = _require_perplexity(settings)
    queries = req.query if isinstance(req.query, list) else [req.query]
    queries = [q.strip() for q in queries if q and q.strip()]
    if not 1 <= len(queries) <= 5:
        raise HTTPException(status_code=422, detail="Provide between 1 and 5 non-empty queries")
    body: dict[str, Any] = {
        "query": queries if len(queries) > 1 else queries[0],
        "max_results": req.max_results,
        "search_type": req.search_type,
    }
    for field in ("country", "search_recency_filter", "search_domain_filter", "search_language_filter"):
        value = getattr(req, field)
        if value:
            body[field] = value
    try:
        response = await client.post(
            f"{PROVIDERS['perplexity'].base_url}/search",
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json=body,
            timeout=min(settings.ai_request_timeout_seconds, 60),
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Perplexity search failed: {type(exc).__name__}") from exc
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail=f"Perplexity search error: {_error_message(response)}")
    data = response.json()
    results = [
        {k: r.get(k) for k in ("title", "url", "snippet", "date", "last_updated")}
        for r in data.get("results") or []
    ]
    return {"id": data.get("id"), "queries": queries, "results": results,
            "estimated_cost_usd": 0.001 if req.search_type == "fast" else 0.005}


# ---------------------------------------------------------------------------
# Optional audit trail in PostgreSQL / Supabase (ai_runs table)
# ---------------------------------------------------------------------------

def _insert_runs(settings: Settings, rows: list[tuple]) -> None:
    assert settings.database_url is not None
    with psycopg.connect(settings.database_url.get_secret_value(), prepare_threshold=None, connect_timeout=5) as conn:
        with conn.cursor() as cur:
            cur.executemany(
                """INSERT INTO ai_runs (task_id, provider, model, prompt_version, input_reference,
                       output_json, requires_human_review)
                   VALUES (%s, %s, %s, %s, %s, %s, true)""",
                rows,
            )
        conn.commit()


async def _persist(settings: Settings, rows: list[tuple]) -> bool:
    if not settings.ai_persist_runs or settings.database_url is None or not rows:
        return False
    try:
        await asyncio.to_thread(_insert_runs, settings, rows)
        return True
    except psycopg.Error as exc:  # audit logging must never break the dashboard
        logger.warning("Could not persist AI runs: %s", type(exc).__name__)
        return False


async def persist_runs(run_id: str, version: str, prompt: str, results: list[ProviderResult], settings: Settings) -> bool:
    rows = [
        (run_id, PROVIDERS[r.provider].vendor, r.model, version, prompt[:1000], Jsonb(r.as_dict()))
        for r in results
    ]
    return await _persist(settings, rows)


async def persist_review(run_id: str, prompt: str, reviews: list[dict], scoreboard: list[dict], settings: Settings) -> bool:
    rows = [
        (run_id, PROVIDERS[rv["reviewer"]].vendor, rv.get("model"), "peer-review-v1", prompt[:1000],
         Jsonb({"review": rv, "scoreboard": scoreboard}))
        for rv in reviews
        if rv.get("reviewer") in PROVIDERS
    ]
    return await _persist(settings, rows)
