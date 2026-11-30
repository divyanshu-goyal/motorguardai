from collections import deque
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import secrets

from flask import Flask, jsonify, request, send_from_directory


ROOT = Path(__file__).resolve().parent
WEB_ROOT = ROOT / "web"
SIMULATION_PATH = ROOT / "motor_status_demo.json"
MODEL_STATUS_LABELS = ("NORMAL", "OVERCURRENT", "UNBALANCE", "OVERHEAT")
MODEL_FEATURES = (
    "vib_rms",
    "vib_mean",
    "vib_std",
    "current_rms",
    "current_mean",
    "current_std",
    "temp_C",
)
_LEGACY_HEALTH_LABELS = ("healthy", "defective")
_LEGACY_HEALTH_NODES = (
    (1, 1, 16, 0, 11155586),
    (3, 2, 9, 0, 7852224),
    (5, 3, 6, 0, 18340183),
    (1, 4, 5, 0, 9315846),
    (-1, 0, 0, 0, 0),
    (-1, 0, 0, 0, 0),
    (4, 7, 8, 0, 4792323),
    (-1, 0, 0, 0, 0),
    (-1, 0, 0, 1, 0),
    (3, 10, 13, 0, 13469773),
    (2, 11, 12, 0, 1536483),
    (-1, 0, 0, 0, 0),
    (-1, 0, 0, 1, 0),
    (3, 14, 15, 0, 16952076),
    (-1, 0, 0, 0, 0),
    (-1, 0, 0, 1, 0),
    (-1, 0, 0, 1, 0),
)

app = Flask(__name__)
_history = deque(maxlen=120)
_vibration_window = deque(maxlen=32)
_latest_health = {
    "status": "waiting",
    "detail": "Waiting for motor readings.",
    "updated_at": None,
}
_last_seen = None
_last_seen_at = None
_latest_current_a = None
_latest_temperature_c = None
INITIAL_SIMULATION_REVISION = secrets.randbits(32)
_simulation = {"category": "NORMAL", "revision": INITIAL_SIMULATION_REVISION}
_demo_samples = None


def _configured_origins():
    return {
        origin.strip()
        for origin in os.environ.get("MOTORGUARD_ALLOWED_ORIGINS", "").split(",")
        if origin.strip()
    }


def _load_demo_samples():
    global _demo_samples
    if _demo_samples is None:
        samples = json.loads(SIMULATION_PATH.read_text(encoding="utf-8"))
        if not isinstance(samples, dict) or set(samples) != set(MODEL_STATUS_LABELS):
            raise RuntimeError("Demo feature file must contain all model status classes.")
        for category, features in samples.items():
            if not isinstance(features, dict) or any(
                name not in features or not _is_finite_number(features[name])
                for name in MODEL_FEATURES
            ):
                raise RuntimeError(f"Invalid demo features for {category}.")
        _demo_samples = samples
    return _demo_samples


def _is_finite_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _legacy_health_prediction(window):
    features = []
    for axis in range(3):
        values = [sample[axis] for sample in window]
        total = sum(values)
        sum_squares = sum(value * value for value in values)
        variance_numerator = 32 * sum_squares - total * total
        if variance_numerator < 0:
            return None
        features.append(math.isqrt(variance_numerator * 1_000_000) // 32)
        features.append((max(values) - min(values)) * 1_000)

    node_index = 0
    for _ in range(5):
        feature, left, right, prediction, threshold = _LEGACY_HEALTH_NODES[node_index]
        if feature < 0:
            return _LEGACY_HEALTH_LABELS[prediction]
        node_index = left if features[feature] <= threshold else right
    return None


def _mark_seen():
    global _last_seen, _last_seen_at
    now = datetime.now(timezone.utc)
    _last_seen = now.isoformat()
    _last_seen_at = now


def _set_health(status, detail):
    _latest_health.update(
        status=status,
        detail=detail,
        updated_at=_last_seen,
    )


@app.after_request
def _add_cors_headers(response):
    origin = request.headers.get("Origin")
    if origin and origin in _configured_origins():
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Vary"] = "Origin"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-API-Key"
    return response


@app.get("/")
def index():
    return send_from_directory(WEB_ROOT, "index.html")


@app.get("/dashboard.css")
@app.get("/dashboard.js")
def dashboard_asset():
    return send_from_directory(WEB_ROOT, request.path.rsplit("/", 1)[-1])


@app.get("/api/status")
def api_status():
    connected = (
        _last_seen_at is not None
        and (datetime.now(timezone.utc) - _last_seen_at).total_seconds() < 10
    )
    return jsonify(
        {
            "connected": connected,
            "last_seen": _last_seen,
            "health": dict(_latest_health),
            "current_a": _latest_current_a,
            "temperature_c": _latest_temperature_c,
            "simulation": dict(_simulation),
            "readings": list(_history),
        }
    )


@app.route("/api/simulation", methods=["GET", "POST", "OPTIONS"])
def api_simulation():
    global _simulation

    if request.method == "OPTIONS":
        return "", 204
    if request.method == "GET":
        token = os.environ.get("MOTORGUARD_INGEST_TOKEN", "")
        supplied_token = request.headers.get("X-API-Key", "")
        if not token:
            return jsonify(error="Ingestion token is not configured."), 503
        if not secrets.compare_digest(supplied_token, token):
            return jsonify(error="Invalid API key."), 401
        category = _simulation["category"]
        return jsonify(
            category=category,
            revision=_simulation["revision"],
            features=_load_demo_samples()[category],
        )

    origins = _configured_origins()
    origin = request.headers.get("Origin")
    if origins and origin not in origins:
        return jsonify(error="Dashboard origin is not allowed."), 403
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Expected a JSON object."), 400
    category = payload.get("category")
    if not isinstance(category, str) or category not in MODEL_STATUS_LABELS:
        return jsonify(error="Unknown simulation category."), 400

    _load_demo_samples()
    _simulation = {
        "category": category,
        "revision": (_simulation["revision"] + 1) & 0xFFFFFFFF,
    }
    return jsonify(
        category=category,
        revision=_simulation["revision"],
    ), 202


@app.route("/api/readings", methods=["POST", "OPTIONS"])
def api_readings():
    global _latest_current_a, _latest_temperature_c

    if request.method == "OPTIONS":
        return "", 204

    token = os.environ.get("MOTORGUARD_INGEST_TOKEN", "")
    if not token:
        return jsonify(error="Ingestion token is not configured."), 503
    supplied_token = request.headers.get("X-API-Key", "")
    if not secrets.compare_digest(supplied_token, token):
        return jsonify(error="Invalid API key."), 401

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Expected a JSON object."), 400

    if "status" in payload or "features" in payload:
        status = payload.get("status")
        features = payload.get("features")
        if not isinstance(status, str) or status not in MODEL_STATUS_LABELS:
            return jsonify(error="Unknown model status."), 400
        if not isinstance(features, dict) or any(
            name not in features or not _is_finite_number(features[name])
            for name in MODEL_FEATURES
        ):
            return jsonify(error="Invalid model features."), 400

        _mark_seen()
        _latest_current_a = float(features["current_rms"])
        _latest_temperature_c = float(features["temp_C"])
        source = "demo data" if payload.get("demo") is True else "ESP32 decision tree"
        _set_health(status, f"{source} predicted {status}.")
        return jsonify(accepted=True), 202

    axes = ("ax", "ay", "az")
    if any(name not in payload or not _is_finite_number(payload[name]) for name in axes):
        return jsonify(error="Readings require finite ax, ay, and az values."), 400

    for name in ("current_a", "temperature_c"):
        if name in payload and payload[name] is not None and not _is_finite_number(payload[name]):
            return jsonify(error=f"{name} must be a finite number."), 400

    health = payload.get("health")
    if health is not None and health not in _LEGACY_HEALTH_LABELS:
        return jsonify(error="Unknown health label."), 400

    reading = {name: float(payload[name]) for name in axes}
    _history.append(reading)
    _vibration_window.append(tuple(int(payload[name]) for name in axes))
    _mark_seen()

    if "current_a" in payload:
        _latest_current_a = payload["current_a"]
    if "temperature_c" in payload:
        _latest_temperature_c = payload["temperature_c"]

    if health is not None:
        _set_health(health, f"ESP32 reported {health}.")
    elif len(_vibration_window) == _vibration_window.maxlen:
        prediction = _legacy_health_prediction(_vibration_window)
        if prediction is not None:
            _set_health(prediction, f"Server classifier predicted {prediction}.")

    return jsonify(accepted=True), 202


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
