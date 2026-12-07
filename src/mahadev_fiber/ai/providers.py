"""AI provider registry and HTTP adapters.

Every provider is called from the server with its key from environment variables.
Adapters normalise each vendor's response into a single ``ProviderResult`` so the
dashboard can compare answers side by side.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import httpx

from mahadev_fiber.config import Settings


@dataclass(frozen=True)
class ProviderSpec:
    """Static description of one AI provider."""

    id: str
    label: str
    vendor: str  # value stored in ai_runs.provider
    protocol: str
    base_url: str
    key_field: str
    models_field: str
    env_vars: tuple[str, ...]
    default_models: tuple[str, ...]
    supports_web_search: bool
    docs_url: str
    key_url: str


PROVIDERS: dict[str, ProviderSpec] = {
    spec.id: spec
    for spec in (
        ProviderSpec(
            id="chatgpt",
            label="ChatGPT (OpenAI)",
            vendor="openai",
            protocol="openai_responses",
            base_url="https://api.openai.com/v1",
            key_field="openai_api_key",
            models_field="openai_models",
            env_vars=("OPENAI_API_KEY",),
            default_models=("gpt-6.2-sol", "gpt-6.2-astra", "gpt-6-luna"),
            supports_web_search=True,
            docs_url="https://developers.openai.com/api/docs/models",
            key_url="https://platform.openai.com/api-keys",
        ),
        ProviderSpec(
            id="claude",
            label="Claude (Anthropic)",
            vendor="anthropic",
            protocol="anthropic_messages",
            base_url="https://api.anthropic.com/v1",
            key_field="anthropic_api_key",
            models_field="anthropic_models",
            env_vars=("ANTHROPIC_API_KEY",),
            default_models=("claude-sonnet-5-5", "claude-opus-5-5", "claude-haiku-5-5"),
            supports_web_search=False,
            docs_url="https://platform.claude.com/docs/en/models/overview",
            key_url="https://console.anthropic.com/settings/keys",
        ),
        ProviderSpec(
            id="gemini",
            label="Gemini (Google)",
            vendor="google",
            protocol="gemini_generate",
            base_url="https://generativelanguage.googleapis.com/v1beta",
            key_field="gemini_api_key",
            models_field="gemini_models",
            env_vars=("GEMINI_API_KEY", "GOOGLE_API_KEY"),
            default_models=("gemini-3.8-flash", "gemini-4-hydrogen", "gemini-4-carbon"),
            supports_web_search=True,
            docs_url="https://ai.google.dev/gemini-api/docs/models",
            key_url="https://aistudio.google.com/apikey",
        ),
        ProviderSpec(
            id="kimi",
            label="Kimi (Moonshot AI)",
            vendor="moonshot",
            protocol="openai_chat",
            base_url="https://api.moonshot.ai/v1",
            key_field="moonshot_api_key",
            models_field="moonshot_models",
            env_vars=("MOONSHOT_API_KEY", "KIMI_API_KEY"),
            default_models=("kimi-k3.1-pro", "kimi-k3.1-pro-highspeed", "kimi-k3"),
            supports_web_search=False,
            docs_url="https://platform.kimi.ai/docs/api/overview",
            key_url="https://platform.kimi.ai/",
        ),
        ProviderSpec(
            id="grok",
            label="Grok (xAI)",
            vendor="xai",
            protocol="openai_responses",
            base_url="https://api.x.ai/v1",
            key_field="xai_api_key",
            models_field="xai_models",
            env_vars=("XAI_API_KEY",),
            default_models=("grok-4.7", "grok-4.3"),
            supports_web_search=True,
            docs_url="https://docs.x.ai/developers/models",
            key_url="https://console.x.ai/",
        ),
        ProviderSpec(
            id="perplexity",
            label="Perplexity",
            vendor="perplexity",
            protocol="perplexity_agent",
            base_url="https://api.perplexity.ai",
            key_field="perplexity_api_key",
            models_field="perplexity_models",
            env_vars=("PERPLEXITY_API_KEY",),
            default_models=(
                "perplexity/sonar",
                "openai/gpt-6.2-sol",
                "anthropic/claude-sonnet-5-5",
                "google/gemini-3.8-flash",
            ),
            supports_web_search=True,
            docs_url="https://docs.perplexity.ai/docs/agent-api/quickstart",
            key_url="https://console.perplexity.ai/",
        ),
    )
}

# Perplexity Agent API effort presets used for research mode (lowest to highest cost).
PERPLEXITY_EFFORTS = ("fast", "low", "medium", "high", "xhigh", "ultra")


class ProviderError(Exception):
    """A provider call failed; the message is safe to show to the operator."""


def get_key(spec: ProviderSpec, settings: Settings) -> str | None:
    secret = getattr(settings, spec.key_field)
    if secret is None:
        return None
    value = secret.get_secret_value().strip()
    return value or None


def models_for(spec: ProviderSpec, settings: Settings) -> list[str]:
    override = getattr(settings, spec.models_field)
    if override:
        models = [m.strip() for m in override.split(",") if m.strip()]
        if models:
            return models
    return list(spec.default_models)


@dataclass
class ChatCall:
    prompt: str
    model: str
    system: str | None = None
    max_output_tokens: int = 2048
    web_search: bool = False
    effort: str | None = None  # Perplexity research mode only


@dataclass
class ProviderResult:
    provider: str
    label: str
    model: str
    ok: bool
    text: str = ""
    citations: list[dict[str, str]] | None = None
    latency_ms: int = 0
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "label": self.label,
            "model": self.model,
            "ok": self.ok,
            "text": self.text,
            "citations": self.citations or [],
            "latency_ms": self.latency_ms,
            "usage": {
                "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens,
                "cost_usd": self.cost_usd,
            },
            "error": self.error,
        }


# ---------------------------------------------------------------------------
# Request builders and response parsers
# ---------------------------------------------------------------------------

def _dedupe(citations: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[str] = set()
    unique = []
    for item in citations:
        url = item.get("url")
        if url and url not in seen:
            seen.add(url)
            unique.append({"url": url, "title": item.get("title") or url})
    return unique


def parse_responses_output(data: dict[str, Any]) -> tuple[str, list[dict[str, str]]]:
    """Parse the OpenAI Responses / Perplexity Agent ``output`` array."""
    texts: list[str] = []
    citations: list[dict[str, str]] = []
    for item in data.get("output") or []:
        kind = item.get("type")
        if kind == "message":
            for part in item.get("content") or []:
                if part.get("type") == "output_text":
                    texts.append(part.get("text", ""))
                    for ann in part.get("annotations") or []:
                        if ann.get("url"):
                            citations.append({"url": ann["url"], "title": ann.get("title", "")})
        elif kind == "search_results":
            for res in item.get("results") or []:
                if res.get("url"):
                    citations.append({"url": res["url"], "title": res.get("title", "")})
    text = "\n".join(t for t in texts if t).strip()
    if not text and isinstance(data.get("output_text"), str):
        text = data["output_text"].strip()
    return text, _dedupe(citations)


def _build_request(
    spec: ProviderSpec, call: ChatCall, key: str
) -> tuple[str, dict[str, str], dict[str, Any]]:
    headers = {"Content-Type": "application/json"}
    if spec.protocol in ("openai_responses", "perplexity_agent"):
        headers["Authorization"] = f"Bearer {key}"
        url = (
            f"{spec.base_url}/v1/agent"
            if spec.protocol == "perplexity_agent"
            else f"{spec.base_url}/responses"
        )
        body: dict[str, Any] = {"input": call.prompt, "max_output_tokens": call.max_output_tokens}
        if call.effort and spec.protocol == "perplexity_agent":
            body["effort"] = call.effort
        else:
            body["model"] = call.model
        if call.system:
            body["instructions"] = call.system
        if call.web_search and not call.effort:
            body["tools"] = [{"type": "web_search"}]
        return url, headers, body
    if spec.protocol == "anthropic_messages":
        headers["x-api-key"] = key
        headers["anthropic-version"] = "2023-06-01"
        body = {
            "model": call.model,
            "max_tokens": call.max_output_tokens,
            "messages": [{"role": "user", "content": call.prompt}],
        }
        if call.system:
            body["system"] = call.system
        return f"{spec.base_url}/messages", headers, body
    if spec.protocol == "gemini_generate":
        headers["x-goog-api-key"] = key
        body = {
            "contents": [{"role": "user", "parts": [{"text": call.prompt}]}],
            "generationConfig": {"maxOutputTokens": call.max_output_tokens},
        }
        if call.system:
            body["systemInstruction"] = {"parts": [{"text": call.system}]}
        if call.web_search:
            body["tools"] = [{"google_search": {}}]
        return f"{spec.base_url}/models/{call.model}:generateContent", headers, body
    if spec.protocol == "openai_chat":
        headers["Authorization"] = f"Bearer {key}"
        messages = []
        if call.system:
            messages.append({"role": "system", "content": call.system})
        messages.append({"role": "user", "content": call.prompt})
        body = {
            "model": call.model,
            "messages": messages,
            "max_completion_tokens": call.max_output_tokens,
        }
        return f"{spec.base_url}/chat/completions", headers, body
    raise ProviderError(f"Unsupported protocol {spec.protocol}")


def _parse_response(spec: ProviderSpec, data: dict[str, Any], result: ProviderResult) -> None:
    if spec.protocol in ("openai_responses", "perplexity_agent"):
        result.text, result.citations = parse_responses_output(data)
        usage = data.get("usage") or {}
        result.input_tokens = usage.get("input_tokens")
        result.output_tokens = usage.get("output_tokens")
        cost = usage.get("cost") or {}
        if isinstance(cost, dict) and cost.get("total_cost") is not None:
            result.cost_usd = float(cost["total_cost"])
        if data.get("model"):
            result.model = data["model"]
    elif spec.protocol == "anthropic_messages":
        result.text = "\n".join(
            b.get("text", "") for b in data.get("content") or [] if b.get("type") == "text"
        ).strip()
        usage = data.get("usage") or {}
        result.input_tokens = usage.get("input_tokens")
        result.output_tokens = usage.get("output_tokens")
    elif spec.protocol == "gemini_generate":
        candidates = data.get("candidates") or []
        first = candidates[0] if candidates else {}
        parts = (first.get("content") or {}).get("parts") or []
        result.text = "\n".join(p.get("text", "") for p in parts if p.get("text")).strip()
        chunks = (first.get("groundingMetadata") or {}).get("groundingChunks") or []
        result.citations = _dedupe(
            [
                {"url": c["web"].get("uri", ""), "title": c["web"].get("title", "")}
                for c in chunks
                if c.get("web")
            ]
        )
        usage = data.get("usageMetadata") or {}
        result.input_tokens = usage.get("promptTokenCount")
        result.output_tokens = usage.get("candidatesTokenCount")
    elif spec.protocol == "openai_chat":
        choices = data.get("choices") or []
        message = (choices[0].get("message") or {}) if choices else {}
        result.text = (message.get("content") or "").strip()
        usage = data.get("usage") or {}
        result.input_tokens = usage.get("prompt_tokens")
        result.output_tokens = usage.get("completion_tokens")


def _error_message(response: httpx.Response) -> str:
    detail = ""
    try:
        payload = response.json()
        err = payload.get("error") if isinstance(payload, dict) else None
        if isinstance(err, dict):
            detail = str(err.get("message") or err.get("type") or "")
        elif isinstance(err, str):
            detail = err
        elif isinstance(payload, dict) and payload.get("detail"):
            detail = str(payload["detail"])
    except ValueError:
        detail = response.text
    detail = " ".join(detail.split())[:300]
    return f"HTTP {response.status_code}" + (f": {detail}" if detail else "")


async def call_provider(
    client: httpx.AsyncClient, spec: ProviderSpec, call: ChatCall, settings: Settings
) -> ProviderResult:
    """Call one provider and always return a result (errors are captured, not raised)."""
    result = ProviderResult(provider=spec.id, label=spec.label, model=call.model, ok=False)
    key = get_key(spec, settings)
    if key is None:
        result.error = f"Not configured: set {spec.env_vars[0]} on the server"
        return result
    started = time.perf_counter()
    try:
        url, headers, body = _build_request(spec, call, key)
        response = await client.post(
            url, headers=headers, json=body, timeout=settings.ai_request_timeout_seconds
        )
        if response.status_code >= 400:
            result.error = _error_message(response)
        else:
            _parse_response(spec, response.json(), result)
            result.ok = bool(result.text)
            if not result.ok:
                result.error = "Provider returned an empty response"
    except httpx.TimeoutException:
        result.error = f"Timed out after {settings.ai_request_timeout_seconds:.0f}s"
    except httpx.HTTPError as exc:
        result.error = f"Network error: {type(exc).__name__}"
    except (ValueError, KeyError, TypeError, ProviderError) as exc:
        result.error = f"Could not parse provider response: {type(exc).__name__}"
    result.latency_ms = int((time.perf_counter() - started) * 1000)
    return result


async def check_provider(
    client: httpx.AsyncClient, spec: ProviderSpec, settings: Settings
) -> tuple[str, str | None]:
    """Validate a key with a free model-list request. Returns (status, detail)."""
    key = get_key(spec, settings)
    if key is None:
        return "not_configured", None
    if spec.protocol == "perplexity_agent":
        # Perplexity's model list is public, so it cannot validate the key. Look up a
        # non-existent Agent response instead: free, 404 with a valid key, 401 without.
        url = f"{spec.base_url}/v1/agent/resp_status_check"
        headers, body, method = {"Authorization": f"Bearer {key}"}, None, "GET"
    elif spec.protocol == "anthropic_messages":
        url = f"{spec.base_url}/models"
        headers, body, method = {"x-api-key": key, "anthropic-version": "2023-06-01"}, None, "GET"
    elif spec.protocol == "gemini_generate":
        url, headers, body, method = f"{spec.base_url}/models", {"x-goog-api-key": key}, None, "GET"
    else:
        url = f"{spec.base_url}/models"
        headers, body, method = {"Authorization": f"Bearer {key}"}, None, "GET"
    try:
        response = await client.request(method, url, headers=headers, json=body, timeout=15)
    except httpx.HTTPError as exc:
        return "unreachable", type(exc).__name__
    if response.status_code in (401, 403):
        return "invalid_key", _error_message(response)
    if response.status_code == 429:
        return "rate_limited", _error_message(response)
    if response.status_code < 300 or (
        spec.protocol == "perplexity_agent" and response.status_code in (400, 404, 422)
    ):
        return "online", None
    return "error", _error_message(response)
