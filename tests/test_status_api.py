import os
import unittest
from unittest.mock import patch


class StatusApiTests(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict(os.environ, {"MOTORGUARD_INGEST_TOKEN": "test-token"})
        self.environment.start()
        import dashboard

        self.dashboard = dashboard
        self.dashboard._history.clear()
        self.dashboard._vibration_window.clear()
        self.dashboard._latest_health.update(
            status="waiting",
            detail="Waiting for motor readings.",
            updated_at=None,
        )
        self.dashboard._last_seen = None
        self.dashboard._last_seen_at = None
        self.dashboard._latest_current_a = None
        self.dashboard._latest_temperature_c = None
        self.dashboard._simulation = {
            "category": "NORMAL",
            "revision": self.dashboard.INITIAL_SIMULATION_REVISION,
        }
        self.client = self.dashboard.app.test_client()

    def tearDown(self):
        self.environment.stop()

    def test_accepts_four_class_model_prediction(self):
        features = {
            "vib_rms": 1.0,
            "vib_mean": 2.0,
            "vib_std": 3.0,
            "current_rms": 4.0,
            "current_mean": 5.0,
            "current_std": 6.0,
            "temp_C": 7.0,
        }
        for label in ("NORMAL", "OVERCURRENT", "UNBALANCE", "OVERHEAT"):
            response = self.client.post(
                "/api/readings",
                headers={"X-API-Key": "test-token"},
                json={"status": label, "demo": True, "features": features},
            )
            self.assertEqual(response.status_code, 202)

        status = self.client.get("/api/status").get_json()
        self.assertEqual(status["health"]["status"], "OVERHEAT")
        self.assertIn("demo data", status["health"]["detail"])
        self.assertEqual(status["current_a"], 4.0)
        self.assertEqual(status["temperature_c"], 7.0)

    def test_rejects_unknown_status_and_incomplete_features(self):
        headers = {"X-API-Key": "test-token"}
        unknown = self.client.post(
            "/api/readings",
            headers=headers,
            json={"status": "BROKEN", "features": {}},
        )
        incomplete = self.client.post(
            "/api/readings",
            headers=headers,
            json={"status": "NORMAL", "features": {"vib_rms": 1}},
        )

        self.assertEqual(unknown.status_code, 400)
        self.assertEqual(incomplete.status_code, 400)

    def test_legacy_readings_keep_server_classifier(self):
        headers = {"X-API-Key": "test-token"}
        for _ in range(32):
            response = self.client.post(
                "/api/readings",
                headers=headers,
                json={"ax": 0, "ay": 0, "az": 0},
            )
            self.assertEqual(response.status_code, 202)

        status = self.client.get("/api/status").get_json()
        self.assertEqual(status["health"]["status"], "healthy")

    def test_simulation_defaults_to_normal_and_device_fetch_requires_token(self):
        response = self.client.get("/api/simulation")
        self.assertEqual(response.status_code, 401)

        response = self.client.get(
            "/api/simulation",
            headers={"X-API-Key": "test-token"},
        )
        self.assertEqual(response.status_code, 200)
        simulation = response.get_json()
        self.assertEqual(simulation["category"], "NORMAL")
        self.assertEqual(
            simulation["revision"],
            self.dashboard.INITIAL_SIMULATION_REVISION,
        )
        self.assertEqual(
            set(simulation["features"]),
            set(self.dashboard.MODEL_FEATURES),
        )

    def test_dashboard_can_select_each_simulation_category(self):
        for category in self.dashboard.MODEL_STATUS_LABELS:
            response = self.client.post(
                "/api/simulation",
                json={"category": category},
            )
            self.assertEqual(response.status_code, 202)
            self.assertEqual(response.get_json()["category"], category)

            device_response = self.client.get(
                "/api/simulation",
                headers={"X-API-Key": "test-token"},
            )
            self.assertEqual(device_response.status_code, 200)
            self.assertEqual(device_response.get_json()["category"], category)

    def test_simulation_rejects_unknown_category_and_untrusted_origin(self):
        invalid_category = self.client.post(
            "/api/simulation",
            json={"category": "UNKNOWN"},
        )
        self.assertEqual(invalid_category.status_code, 400)

        with patch.dict(
            os.environ,
            {"MOTORGUARD_ALLOWED_ORIGINS": "https://dashboard.example"},
        ):
            rejected_origin = self.client.post(
                "/api/simulation",
                headers={"Origin": "https://untrusted.example"},
                json={"category": "NORMAL"},
            )
        self.assertEqual(rejected_origin.status_code, 403)


if __name__ == "__main__":
    unittest.main()
