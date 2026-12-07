"""Request and response models for the AI Command Centre endpoints."""
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

Prompt = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20000)]
ProviderId = Literal["chatgpt", "claude", "gemini", "kimi", "grok", "perplexity"]


class Target(BaseModel):
    provider: ProviderId
    model: str | None = Field(default=None, max_length=120, description="Defaults to the provider's first model")


class CompareRequest(BaseModel):
    """Send one prompt to several providers in parallel."""

    prompt: Prompt
    system: str | None = Field(default=None, max_length=8000)
    targets: list[Target] = Field(min_length=1, max_length=12)
    web_search: bool = Field(default=False, description="Enable provider web search where supported")
    max_output_tokens: int | None = Field(default=None, gt=0, le=32000)


class ReviewCandidate(BaseModel):
    provider: ProviderId
    model: str = Field(max_length=120)
    text: str = Field(min_length=1, max_length=60000)


class ReviewRequest(BaseModel):
    """Ask AI reviewers to evaluate each other's answers to the same prompt."""

    prompt: Prompt
    responses: list[ReviewCandidate] = Field(min_length=2, max_length=12)
    reviewers: list[Target] = Field(min_length=1, max_length=12)
    exclude_self_review: bool = Field(
        default=True, description="A reviewer does not score answers from its own provider"
    )
    run_id: str | None = Field(default=None, max_length=64)


class ResearchRequest(BaseModel):
    """Perplexity web-grounded research with citations (Agent API)."""

    query: Prompt
    effort: Literal["fast", "low", "medium", "high"] = "low"
    model: str | None = Field(default=None, max_length=120, description="Use a model instead of an effort preset")
    instructions: str | None = Field(default=None, max_length=8000)
    max_output_tokens: int | None = Field(default=None, gt=0, le=32000)


class SearchRequest(BaseModel):
    """Perplexity Search API: ranked web results, no generated answer."""

    query: str | list[str]
    max_results: int = Field(default=10, ge=1, le=20)
    search_type: Literal["web", "fast"] = "web"
    country: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    search_recency_filter: Literal["hour", "day", "week", "month", "year"] | None = None
    search_domain_filter: list[str] | None = Field(default=None, max_length=50)
    search_language_filter: list[str] | None = Field(default=None, max_length=20)
