"""Focused operational endpoint, configuration, and dashboard tests."""

import unittest
from unittest.mock import patch

from app import create_app
from backend.models import STATUS_CACHED, STATUS_NOT_CONNECTED, STATUS_UNAVAILABLE
from backend.services import operations_service
from config import Config, ProductionConfig


class ProductionConfigForTest(ProductionConfig):
    SECRET_KEY = "test-production-key-with-sufficient-length"
    CORS_ORIGINS = []


class OperationsEndpointTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()
        with operations_service._lock:
            operations_service._diagnostics_cache = None
            operations_service._diagnostics_checked_at = 0.0
            operations_service._request_samples.clear()
            operations_service._external_samples.clear()
            operations_service._error_samples.clear()
            operations_service._request_counts.clear()

    def dependency_patches(self):
        return (
            patch(
                "backend.services.operations_service.get_db_status",
                return_value={"status": STATUS_NOT_CONNECTED},
            ),
            patch(
                "backend.services.operations_service.get_current_weather",
                return_value={"status": STATUS_CACHED},
            ),
            patch(
                "backend.services.operations_service.get_geographic_features",
                return_value={"status": STATUS_UNAVAILABLE, "count": 0},
            ),
        )

    def test_health_readiness_and_operations_endpoints(self):
        patches = self.dependency_patches()
        for item in patches:
            item.start()
        self.addCleanup(patch.stopall)

        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.get_json()["data"]["status"], "healthy")
        health.close()

        ready = self.client.get("/ready")
        self.assertEqual(ready.status_code, 200)
        self.assertTrue(ready.get_json()["data"]["ready"])
        self.assertEqual(
            ready.get_json()["data"]["dependencies"]["database"],
            STATUS_NOT_CONNECTED,
        )

        credential = "test-gemini-secret-that-must-not-leak"
        with patch.object(Config, "GEMINI_API_KEY", credential):
            with operations_service._lock:
                operations_service._diagnostics_cache = None
            operations = self.client.get("/api/operations/status")
        self.assertEqual(operations.status_code, 200)
        data = operations.get_json()["data"]
        self.assertIn(data["status"], {"healthy", "degraded"})
        self.assertEqual(data["database_status"], STATUS_NOT_CONNECTED)
        self.assertEqual(data["external_data_status"]["weather"], STATUS_CACHED)
        self.assertEqual(data["external_data_status"]["geographic"], STATUS_UNAVAILABLE)
        self.assertEqual(data["gemini_status"], "CONFIGURED_UNCHECKED")
        self.assertIn("diagnostics", data)
        self.assertIn("performance", data)
        self.assertNotIn(credential, str(data))
        self.assertTrue(operations.headers.get("X-Request-ID"))
        operations.close()

    def test_missing_gemini_credentials_are_reported_without_disabling_readiness(self):
        patches = self.dependency_patches()
        for item in patches:
            item.start()
        self.addCleanup(patch.stopall)

        with patch.object(Config, "GEMINI_API_KEY", ""):
            with operations_service._lock:
                operations_service._diagnostics_cache = None
            operations = self.client.get("/api/operations/status")
            ready = self.client.get("/ready")
        data = operations.get_json()["data"]
        self.assertEqual(data["gemini_status"], "NOT_CONFIGURED")
        self.assertIn("RULE_BASED_FALLBACK", str(data["diagnostics"]))
        self.assertTrue(ready.get_json()["data"]["ready"])
        operations.close()
        ready.close()

    def test_readiness_ignores_optional_dependency_degradation(self):
        patches = self.dependency_patches()
        for item in patches:
            item.start()
        self.addCleanup(patch.stopall)

        response = self.client.get("/ready")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["data"]["ready"])
        self.assertEqual(
            response.get_json()["data"]["dependencies"]["geographic"],
            STATUS_UNAVAILABLE,
        )
        response.close()

    def test_operations_status_caches_dependency_checks(self):
        patches = self.dependency_patches()
        mocks = [item.start() for item in patches]
        self.addCleanup(patch.stopall)

        first = self.client.get("/api/operations/status")
        second = self.client.get("/api/operations/status")
        for dependency in mocks:
            self.assertEqual(dependency.call_count, 1)
        first.close()
        second.close()

    def test_dashboard_and_operations_static_asset_are_served(self):
        dashboard = self.client.get("/")
        script = self.client.get("/js/operations.js")
        self.assertEqual(dashboard.status_code, 200)
        self.assertIn(b"CITY OPERATIONS CENTER", dashboard.data)
        self.assertEqual(script.status_code, 200)
        self.assertIn(b"NOT_AVAILABLE", script.data)
        dashboard.close()
        script.close()

    def test_server_errors_are_safe_and_request_id_is_returned(self):
        @self.app.get("/test-internal-error")
        def internal_error():
            raise RuntimeError("private diagnostic detail")

        patches = self.dependency_patches()
        for item in patches:
            item.start()
        self.addCleanup(patch.stopall)

        response = self.client.get("/test-internal-error")
        self.assertEqual(response.status_code, 500)
        self.assertNotIn(b"private diagnostic detail", response.data)
        self.assertTrue(response.headers.get("X-Request-ID"))
        response.close()
        operations = self.client.get("/api/operations/status")
        self.assertTrue(operations.get_json()["success"])
        self.assertEqual(
            operations.get_json()["data"]["recent_errors"][-1]["path"],
            "/test-internal-error",
        )
        operations.close()


class ProductionConfigurationTests(unittest.TestCase):
    def test_production_turns_off_debug_and_uses_secure_cookie_settings(self):
        app = create_app(ProductionConfigForTest)
        self.assertFalse(app.config["DEBUG"])
        self.assertTrue(app.config["SESSION_COOKIE_SECURE"])
        self.assertTrue(app.config["SESSION_COOKIE_HTTPONLY"])
        self.assertEqual(app.config["SESSION_COOKIE_SAMESITE"], "Lax")

    def test_production_requires_secret_and_rejects_wildcard_cors(self):
        class MissingSecretProduction(ProductionConfig):
            SECRET_KEY = ""

        with self.assertRaises(RuntimeError):
            create_app(MissingSecretProduction)

        class UnsafeProductionConfig(ProductionConfigForTest):
            CORS_ORIGINS = ["*"]

        with self.assertRaises(RuntimeError):
            create_app(UnsafeProductionConfig)

    def test_request_size_limit_is_applied(self):
        class SmallBodyConfig(ProductionConfigForTest):
            MAX_CONTENT_LENGTH = 16

        app = create_app(SmallBodyConfig)
        app.config["TESTING"] = True
        response = app.test_client().post(
            "/api/agents/run",
            data=b"x" * 32,
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 413)
        self.assertIn("success", response.get_json())


if __name__ == "__main__":
    unittest.main()
