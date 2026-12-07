"""AI Command Centre tests. All provider HTTP calls are mocked: no keys, no cost."""
import json
import unittest
from typing import Any, cast

import httpx
from fastapi.testclient import TestClient

from mahadev_fiber.ai.router import get_http_client
from mahadev_fiber.ai.service import extract_json
from mahadev_fiber.config import Settings, get_settings
from mahadev_fiber.main import app

AUTH = {"Authorization": "Bearer test-only-token"}
FAKE_KEYS = {
    "openai_api_key": "sk-test-openai",
    "anthropic_api_key": "sk-test-anthropic",
    "gemini_api_key": "test-gemini",
    "moonshot_api_key": "sk-test-kimi",
    "xai_api_key": "xai-test",
    "perplexity_api_key": "pplx-test-secret",
}

REVIEW_JSON = json.dumps({
    "evaluations": [
        {"label": "A", "accuracy": 8, "completeness": 7, "clarity": 9, "evidence": 6, "overall": 8},
        {"label": "B", "accuracy": 6, "completeness": 6, "clarity": 7, "evidence": 9, "overall": 6},
        {"label": "C", "accuracy": 9, "completeness": 9, "clarity": 8, "evidence": 9, "overall": 9},
    ],
    "ranking": ["C", "A", "B"], "best": "C", "summary": "C is best sourced.",
})


class MockProviders:
    """Records requests and returns realistic payloads for each vendor API."""

    def __init__(self, reply: str = "ok answer", review: bool = False) -> None:
        self.requests: list[httpx.Request] = []
        self.reply = REVIEW_JSON if review else reply

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        host, path = request.url.host, request.url.path
        body = json.loads(request.content) if request.content else {}
        text = self.reply
        if host == "api.perplexity.ai" and path == "/search":
            return httpx.Response(200, json={"id": "s1", "results": [
                {"title": "UAE customs", "url": "https://example.gov.ae/tariff", "snippet": "HS 5503", "date": "2026-11-01"}]})
        if host == "api.perplexity.ai" and path.startswith("/v1/agent/"):
            return httpx.Response(404, json={"error": {"message": "not found"}})
        if host == "api.perplexity.ai" and path == "/v1/agent":
            return httpx.Response(200, json={
                "model": body.get("model") or "perplexity/sonar",
                "output": [
                    {"type": "search_results", "results": [{"title": "Src", "url": "https://example.com/a"}]},
                    {"type": "message", "content": [{"type": "output_text", "text": f"pplx: {text}", "annotations": []}]},
                ],
                "usage": {"input_tokens": 10, "output_tokens": 20, "cost": {"total_cost": 0.0042}},
            })
        if host in ("api.openai.com", "api.x.ai") and path.endswith("/responses"):
            return httpx.Response(200, json={"model": body["model"], "output": [
                {"type": "message", "content": [{"type": "output_text", "text": text,
                 "annotations": [{"type": "url_citation", "url": "https://example.com/o", "title": "O"}]}]}],
                "usage": {"input_tokens": 5, "output_tokens": 7}})
        if host == "api.anthropic.com" and path == "/v1/messages":
            return httpx.Response(200, json={"content": [{"type": "text", "text": text}],
                                             "usage": {"input_tokens": 3, "output_tokens": 4}})
        if host == "generativelanguage.googleapis.com" and path.endswith(":generateContent"):
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": text}]},
                "groundingMetadata": {"groundingChunks": [{"web": {"uri": "https://example.com/g", "title": "G"}}]}}],
                "usageMetadata": {"promptTokenCount": 2, "candidatesTokenCount": 3}})
        if host == "api.moonshot.ai" and path == "/v1/chat/completions":
            return httpx.Response(200, json={"choices": [{"message": {"content": text}}],
                                             "usage": {"prompt_tokens": 1, "completion_tokens": 2}})
        if path.endswith("/models"):
            return httpx.Response(401 if host == "api.x.ai" else 200, json={"data": []})
        return httpx.Response(404, json={"error": "unexpected"})


class AiTestCase(unittest.TestCase):
    keys: dict[str, Any] = FAKE_KEYS

    def setUp(self) -> None:
        self.mock = MockProviders()
        keys = {name: None for name in FAKE_KEYS} | self.keys
        settings = Settings(_env_file=None, database_url=None, api_token="test-only-token", **cast(Any, keys))
        app.dependency_overrides[get_settings] = lambda: settings

        async def client():
            async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: self.mock(r))) as c:
                yield c

        app.dependency_overrides[get_http_client] = client
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()


class ProviderCatalogueTests(AiTestCase):
    def test_requires_bearer_token(self) -> None:
        self.assertEqual(self.client.get("/api/v1/ai/providers").status_code, 401)
        self.assertEqual(self.client.post("/api/v1/ai/compare", json={}).status_code, 401)

    def test_lists_all_six_providers_including_perplexity(self) -> None:
        data = self.client.get("/api/v1/ai/providers", headers=AUTH).json()
        ids = [p["id"] for p in data["providers"]]
        self.assertEqual(ids, ["chatgpt", "claude", "gemini", "kimi", "grok", "perplexity"])
        pplx = data["providers"][-1]
        self.assertTrue(pplx["configured"])
        self.assertEqual(pplx["default_model"], "perplexity/sonar")
        self.assertIn("PERPLEXITY_API_KEY", pplx["env_vars"])

    def test_never_returns_key_values(self) -> None:
        raw = self.client.get("/api/v1/ai/providers?check=true", headers=AUTH).text
        for secret in FAKE_KEYS.values():
            self.assertNotIn(secret, raw)

    def test_live_status_check(self) -> None:
        data = self.client.get("/api/v1/ai/providers?check=true", headers=AUTH).json()
        status = {p["id"]: p["status"] for p in data["providers"]}
        self.assertEqual(status["perplexity"], "online")
        self.assertEqual(status["chatgpt"], "online")
        self.assertEqual(status["grok"], "invalid_key")


class CompareTests(AiTestCase):
    def test_same_prompt_to_all_providers(self) -> None:
        targets = [{"provider": p} for p in ["chatgpt", "claude", "gemini", "kimi", "grok", "perplexity"]]
        res = self.client.post("/api/v1/ai/compare", headers=AUTH,
                               json={"prompt": "Polyester fibre HS code?", "targets": targets, "web_search": True})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(len(data["results"]), 6)
        self.assertTrue(all(r["ok"] for r in data["results"]), data["results"])
        by = {r["provider"]: r for r in data["results"]}
        self.assertEqual(by["perplexity"]["text"], "pplx: ok answer")
        self.assertEqual(by["perplexity"]["usage"]["cost_usd"], 0.0042)
        self.assertEqual(by["perplexity"]["citations"][0]["url"], "https://example.com/a")
        self.assertEqual(by["gemini"]["citations"][0]["url"], "https://example.com/g")
        self.assertFalse(data["persisted"])

    def test_perplexity_request_format(self) -> None:
        self.client.post("/api/v1/ai/compare", headers=AUTH, json={
            "prompt": "hi", "targets": [{"provider": "perplexity", "model": "anthropic/claude-sonnet-5-5"}],
            "web_search": True})
        req = next(r for r in self.mock.requests if r.url.host == "api.perplexity.ai")
        self.assertEqual(str(req.url), "https://api.perplexity.ai/v1/agent")
        self.assertEqual(req.headers["authorization"], "Bearer pplx-test-secret")
        body = json.loads(req.content)
        self.assertEqual(body["model"], "anthropic/claude-sonnet-5-5")
        self.assertEqual(body["tools"], [{"type": "web_search"}])
        self.assertIn("Never invent", body["instructions"])

    def test_web_search_not_sent_to_unsupported_providers(self) -> None:
        self.client.post("/api/v1/ai/compare", headers=AUTH, json={
            "prompt": "hi", "targets": [{"provider": "claude"}, {"provider": "kimi"}], "web_search": True})
        for req in self.mock.requests:
            self.assertNotIn("tools", json.loads(req.content))

    def test_provider_failure_is_isolated(self) -> None:
        original = self.mock.__call__

        def flaky(request):
            if request.url.host == "api.anthropic.com":
                return httpx.Response(529, json={"error": {"type": "overloaded_error", "message": "Overloaded"}})
            return original(request)

        self.mock = type("M", (), {"__call__": staticmethod(flaky), "requests": []})()
        data = self.client.post("/api/v1/ai/compare", headers=AUTH, json={
            "prompt": "hi", "targets": [{"provider": "claude"}, {"provider": "perplexity"}]}).json()
        by = {r["provider"]: r for r in data["results"]}
        self.assertFalse(by["claude"]["ok"])
        self.assertIn("529", by["claude"]["error"])
        self.assertTrue(by["perplexity"]["ok"])

    def test_provider_limit_enforced(self) -> None:
        res = self.client.post("/api/v1/ai/compare", headers=AUTH, json={
            "prompt": "hi", "targets": [{"provider": "perplexity"}] * 7})
        self.assertEqual(res.status_code, 422)


class UnconfiguredTests(AiTestCase):
    keys = {"perplexity_api_key": None}

    def test_unconfigured_provider_reports_env_var(self) -> None:
        data = self.client.post("/api/v1/ai/compare", headers=AUTH, json={
            "prompt": "hi", "targets": [{"provider": "chatgpt"}]}).json()
        self.assertFalse(data["results"][0]["ok"])
        self.assertIn("OPENAI_API_KEY", data["results"][0]["error"])
        self.assertEqual(self.mock.requests, [])

    def test_search_requires_perplexity_key(self) -> None:
        res = self.client.post("/api/v1/ai/search", headers=AUTH, json={"query": "x"})
        self.assertEqual(res.status_code, 503)


class ReviewTests(AiTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.mock = MockProviders(review=True)

    def test_peer_review_scoreboard_and_self_exclusion(self) -> None:
        res = self.client.post("/api/v1/ai/review", headers=AUTH, json={
            "prompt": "Q",
            "responses": [
                {"provider": "chatgpt", "model": "gpt-6.2-sol", "text": "answer one"},
                {"provider": "claude", "model": "claude-sonnet-5-5", "text": "answer two"},
                {"provider": "perplexity", "model": "perplexity/sonar", "text": "answer three"},
            ],
            "reviewers": [{"provider": "perplexity"}, {"provider": "gemini"}],
        })
        self.assertEqual(res.status_code, 200)
        data = res.json()
        pplx = next(r for r in data["reviews"] if r["reviewer"] == "perplexity")
        self.assertEqual(pplx["reviewed_labels"], ["A", "B"])  # own answer C excluded
        self.assertNotIn("C", [e["label"] for e in pplx["evaluations"]])
        # Prompt sent to the Perplexity reviewer must not contain its own answer.
        sent = [json.loads(r.content) for r in self.mock.requests if r.url.host == "api.perplexity.ai"]
        self.assertNotIn("answer three", sent[0]["input"])
        self.assertEqual(data["winner"]["label"], "C")  # Gemini scored C 9, nobody else saw it
        self.assertEqual(data["labels"]["C"]["provider"], "perplexity")


class PerplexityResearchSearchTests(AiTestCase):
    def test_research_uses_effort_preset(self) -> None:
        data = self.client.post("/api/v1/ai/research", headers=AUTH,
                                json={"query": "Gulf PET fibre buyers", "effort": "medium"}).json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["effort"], "medium")
        body = json.loads(self.mock.requests[0].content)
        self.assertEqual(body["effort"], "medium")
        self.assertNotIn("model", body)

    def test_search_api(self) -> None:
        data = self.client.post("/api/v1/ai/search", headers=AUTH, json={
            "query": ["fibre importers UAE", "PET buyers KSA"], "search_type": "fast", "country": "AE",
            "search_recency_filter": "month"}).json()
        self.assertEqual(data["results"][0]["url"], "https://example.gov.ae/tariff")
        self.assertEqual(data["estimated_cost_usd"], 0.001)
        body = json.loads(self.mock.requests[0].content)
        self.assertEqual(body["query"], ["fibre importers UAE", "PET buyers KSA"])
        self.assertEqual(body["search_type"], "fast")
        self.assertEqual(body["country"], "AE")

    def test_search_rejects_more_than_five_queries(self) -> None:
        res = self.client.post("/api/v1/ai/search", headers=AUTH, json={"query": ["q"] * 6})
        self.assertEqual(res.status_code, 422)


class JsonExtractionTests(unittest.TestCase):
    def test_extracts_fenced_json(self) -> None:
        self.assertEqual(extract_json('```json\n{"best": "A"}\n```'), {"best": "A"})
        self.assertEqual(extract_json('Sure! {"best": "B"} done'), {"best": "B"})
        self.assertIsNone(extract_json("no json here"))


if __name__ == "__main__":
    unittest.main()
