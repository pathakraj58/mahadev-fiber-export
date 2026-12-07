"""API smoke tests; no live database or credentials required."""
import unittest
from fastapi.testclient import TestClient
from mahadev_fiber.config import Settings, get_settings
from mahadev_fiber.main import app

class ApiSmokeTests(unittest.TestCase):
    def setUp(self) -> None:
        app.dependency_overrides[get_settings] = lambda: Settings(database_url=None, api_token="test-only-token")
        self.client = TestClient(app)
    def tearDown(self) -> None:
        app.dependency_overrides.clear()
    def test_liveness_without_database(self) -> None:
        response = self.client.get("/health/live")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
    def test_readiness_without_database(self) -> None:
        self.assertEqual(self.client.get("/health/ready").status_code, 503)
    def test_lead_write_requires_bearer_token(self) -> None:
        response = self.client.post("/api/v1/leads", json={"company_name":"Example Industrial Ltd","lead_type":"buyer","product_or_service":"Packaging machinery","source_url":"https://example.com/buyers"})
        self.assertEqual(response.status_code, 401)
    def test_invalid_lead_type_is_rejected(self) -> None:
        response = self.client.post("/api/v1/leads", headers={"Authorization":"Bearer test-only-token"}, json={"company_name":"Example Industrial Ltd","lead_type":"unknown","product_or_service":"Packaging machinery","source_url":"https://example.com/buyers"})
        self.assertEqual(response.status_code, 422)

if __name__ == "__main__":
    unittest.main()
