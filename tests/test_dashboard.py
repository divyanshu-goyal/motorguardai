import os
import math
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from export_motor_model import (
    fixed_point_features,
    load_model,
    verify_windows,
)
from train_motor_health import load_windows


class DashboardApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.token = "test-token"
        environment = patch.dict(os.environ, {"MOTORGUARD_INGEST_TOKEN": cls.token})
        environment.start()
        cls.addClassCleanup(environment.stop)
        import dashboard

        cls.dashboard = dashboard

    def setUp(self):
        self.dashboard._history.clear()
        self.dashboard._vibration_window.clear()
        self.dashboard._latest_health.update(
            status="waiting",
            detail="Waiting for 32 vibration readings",
            updated_at=None,
        )
        self.client = self.dashboard.app.test_client()

    def test_dashboard_and_assets_are_served(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"MOTOR HEALTH", response.data)
        response.close()
        asset_response = self.client.get("/dashboard.js")
        self.assertEqual(asset_response.status_code, 200)
        asset_response.close()

    def test_api_cors_is_limited_to_configured_origin(self):
        origin = "https://motorguard-demo.vercel.app"
        with patch.dict(os.environ, {"MOTORGUARD_ALLOWED_ORIGINS": origin}):
            response = self.client.get("/api/status", headers={"Origin": origin})
            preflight = self.client.options(
                "/api/readings",
                headers={
                    "Origin": origin,
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "content-type,x-api-key",
                },
            )
            rejected = self.client.get(
                "/api/status",
                headers={"Origin": "https://untrusted.example"},
            )
        self.assertEqual(response.headers.get("Access-Control-Allow-Origin"), origin)
        self.assertIn("X-API-Key", preflight.headers.get("Access-Control-Allow-Headers", ""))
        self.assertIsNone(rejected.headers.get("Access-Control-Allow-Origin"))

    def test_ingest_requires_configured_token(self):
        with patch.dict(os.environ, {"MOTORGUARD_INGEST_TOKEN": ""}):
            response = self.client.post("/api/readings", json={})
        self.assertEqual(response.status_code, 503)

    def test_ingest_rejects_bad_readings(self):
        response = self.client.post(
            "/api/readings",
            headers={"X-API-Key": self.token},
            json={"ax": 1, "ay": "bad", "az": 3},
        )
        self.assertEqual(response.status_code, 400)

    def test_ingest_accepts_and_reports_esp32_health_prediction(self):
        response = self.client.post(
            "/api/readings",
            headers={"X-API-Key": self.token},
            json={
                "ax": 1,
                "ay": 2,
                "az": 3,
                "current_a": 1.0,
                "temperature_c": 25.0,
                "health": "defective",
            },
        )
        self.assertEqual(response.status_code, 202)
        status = self.client.get("/api/status").get_json()
        self.assertEqual(status["health"]["status"], "defective")
        self.assertIn("ESP32", status["health"]["detail"])

    def test_ingest_rejects_unknown_health_label(self):
        response = self.client.post(
            "/api/readings",
            headers={"X-API-Key": self.token},
            json={"ax": 1, "ay": 2, "az": 3, "health": "unknown"},
        )
        self.assertEqual(response.status_code, 400)

    def test_ingest_updates_dashboard_and_health_after_a_full_window(self):
        for sample in range(32):
            response = self.client.post(
                "/api/readings",
                headers={"X-API-Key": self.token},
                json={
                    "ax": sample,
                    "ay": sample + 1,
                    "az": sample + 2,
                    "current_a": 1.25,
                    "temperature_c": 32.5,
                },
            )
            self.assertEqual(response.status_code, 202)

        status = self.client.get("/api/status").get_json()
        self.assertTrue(status["connected"])
        self.assertEqual(len(status["readings"]), 32)
        self.assertEqual(status["current_a"], 1.25)
        self.assertEqual(status["temperature_c"], 32.5)
        self.assertIn(status["health"]["status"], ("healthy", "defective"))


class FixedPointModelTests(unittest.TestCase):
    def test_fixed_point_model_matches_sklearn_on_saved_motor_captures(self):
        root = Path(__file__).resolve().parents[1]
        model = load_model(root / "motor_health_tree.joblib")["model"]
        windows = []
        for filename in (
            "motor_readings.csv",
            "motor_off.csv",
            "motor_readings_zero_partial_20261125.csv",
        ):
            capture_windows, _ = load_windows(root / filename)
            windows.extend(capture_windows)

        self.assertEqual(verify_windows(model, windows), 66)

    def test_fixed_point_model_matches_random_int16_windows(self):
        root = Path(__file__).resolve().parents[1]
        model = load_model(root / "motor_health_tree.joblib")["model"]
        rng = np.random.default_rng(42)
        windows = []
        for _ in range(256):
            amplitude = float(10 ** rng.uniform(1, 4.4))
            offset = rng.integers(-20000, 20000, size=(1, 3))
            samples = np.rint(
                offset + rng.normal(0, amplitude, size=(32, 3))
            )
            windows.append(
                np.clip(samples, -32768, 32767).astype(np.int16)
            )

        self.assertEqual(verify_windows(model, windows), len(windows))

    def test_features_use_milli_counts(self):
        window = np.zeros((32, 3), dtype=np.int16)
        window[:, 0] = np.arange(32, dtype=np.int16)
        total = sum(range(32))
        sum_squares = sum(value * value for value in range(32))
        variance_numerator = 32 * sum_squares - total * total
        features = fixed_point_features(window)
        self.assertEqual(
            features[0],
            math.isqrt(variance_numerator * 1_000_000) // 32,
        )
        self.assertEqual(features[1], 31_000)
        self.assertEqual(features[2:].tolist(), [0, 0, 0, 0])


if __name__ == "__main__":
    unittest.main()
