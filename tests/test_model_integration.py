from __future__ import annotations

import json
from pathlib import Path

import joblib
import pytest
from fastapi.testclient import TestClient
from sklearn.linear_model import Ridge

from app.interval import MondrianLogConformalCalibrator, SplitConformalCalibrator
from app.main import create_app
from app.runtime import MODEL_FEATURES, PredictionRuntime

MODEL_DIR = Path("models")

VALID_REQUEST = {
    "make": "Toyota",
    "model": "Corolla",
    "year": 2020,
    "mileage_km": 65_000,
    "engine_cc": 1_798,
    "engine_power_km": 122,
    "fuel_type": "Hybryda",
    "gearbox": "Automatyczna",
    "transmission": "Napęd na przednie koła",
    "body_type": "Hatchback",
    "region": "Mazowieckie",
    "asking_price_pln": 64_000,
}


def require_artifact() -> None:
    if not (MODEL_DIR / "price-lightgbm.joblib").is_file() or not (
        MODEL_DIR / "manifest.json"
    ).is_file():
        pytest.skip("brak models/price-lightgbm.joblib lub models/manifest.json")


def test_real_artifact_matches_runtime_contract() -> None:
    require_artifact()
    manifest = json.loads((MODEL_DIR / "manifest.json").read_text(encoding="utf-8"))

    runtime = PredictionRuntime.from_files(MODEL_DIR)

    assert manifest["features"] == MODEL_FEATURES
    assert manifest["scope"] == "Używane"
    assert manifest["target_transform"] == "log1p"
    assert 0 < manifest["interval_coverage"] < 1
    assert runtime.method == manifest["method"]
    assert runtime.model_version == manifest["model_version"]
    assert runtime.data_version == manifest["data_version"]


def test_predict_with_real_artifact_returns_estimate_interval_and_comparison() -> None:
    require_artifact()
    client = TestClient(create_app(model_dir=MODEL_DIR))

    response = client.post("/predict", json=VALID_REQUEST)

    assert response.status_code == 200
    body = response.json()
    estimate = body["estimated_price_pln"]
    lower = body["prediction_interval_pln"]["lower"]
    upper = body["prediction_interval_pln"]["upper"]
    assert estimate > 0
    assert 0 < lower <= estimate <= upper
    assert body["asking_price_pln"] == VALID_REQUEST["asking_price_pln"]
    assert body["comparison"] == "around_estimate"
    assert body["currency"] == "PLN"
    assert body["method"] == "lightgbm_log_target"
    assert body["model_version"] == "lgbm-used-v1"
    assert body["data_version"] == "otomoto-2026-11-01"


def test_real_artifact_comparison_uses_interval_bounds() -> None:
    require_artifact()
    client = TestClient(create_app(model_dir=MODEL_DIR))
    base = client.post("/predict", json=VALID_REQUEST).json()
    lower = base["prediction_interval_pln"]["lower"]
    upper = base["prediction_interval_pln"]["upper"]

    below = client.post(
        "/predict", json={**VALID_REQUEST, "asking_price_pln": max(1_000.0, lower - 1)}
    )
    above = client.post("/predict", json={**VALID_REQUEST, "asking_price_pln": upper + 1})

    assert below.status_code == 200
    assert below.json()["comparison"] == "below_estimate"
    assert above.status_code == 200
    assert above.json()["comparison"] == "above_estimate"


def write_artifact(tmp_path: Path, bundle: object, manifest: dict[str, object]) -> None:
    joblib.dump(bundle, tmp_path / "price-lightgbm.joblib")
    (tmp_path / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
    )


def valid_manifest(**overrides: object) -> dict[str, object]:
    manifest: dict[str, object] = {
        "model_version": "test-v1",
        "data_version": "test-data-v1",
        "method": "lightgbm_log_target",
        "target_transform": "log1p",
        "features": list(MODEL_FEATURES),
        "scope": "Używane",
        "interval_method": "split_conformal_mondrian_log_price_band",
        "interval_coverage": 0.8,
    }
    manifest.update(overrides)
    return manifest


def test_artifact_without_calibrator_returns_503(tmp_path: Path) -> None:
    write_artifact(tmp_path, {"pipeline": Ridge()}, valid_manifest())
    client = TestClient(create_app(model_dir=tmp_path))

    response = client.post("/predict", json=VALID_REQUEST)

    assert response.status_code == 503
    assert response.json()["error"] == "model_not_ready"
    assert "estimated_price_pln" not in response.json()


def test_manifest_with_wrong_feature_order_returns_503(tmp_path: Path) -> None:
    write_artifact(
        tmp_path,
        {"pipeline": Ridge(), "interval_calibrator": SplitConformalCalibrator(1_000.0, 0.8)},
        valid_manifest(features=list(reversed(MODEL_FEATURES))),
    )
    client = TestClient(create_app(model_dir=tmp_path))

    response = client.post("/predict", json=VALID_REQUEST)

    assert response.status_code == 503
    assert response.json()["error"] == "model_not_ready"


def test_split_conformal_calibrator_contains_point_and_validates_input() -> None:
    calibrator = SplitConformalCalibrator.fit(
        actual_pln=[100.0, 200.0, 300.0],
        predicted_pln=[90.0, 210.0, 300.0],
        coverage=0.8,
    )

    lower, upper = calibrator.predict_interval(195.0, None)

    assert 0 < lower <= 195.0 <= upper
    with pytest.raises(ValueError):
        SplitConformalCalibrator.fit([100.0], [90.0], coverage=1.0)
    with pytest.raises(ValueError):
        calibrator.predict_interval(0.0, None)


def test_mondrian_calibrator_uses_price_band_and_contains_point() -> None:
    calibrator = MondrianLogConformalCalibrator.fit(
        actual_pln=[9_000.0, 10_000.0, 50_000.0, 60_000.0, 150_000.0, 180_000.0],
        predicted_pln=[10_000.0, 10_000.0, 55_000.0, 55_000.0, 160_000.0, 160_000.0],
        coverage=0.8,
        edges_pln=(15_000.0, 30_000.0, 60_000.0, 120_000.0),
    )

    lower_cheap, upper_cheap = calibrator.predict_interval(10_000.0, None)
    lower_expensive, upper_expensive = calibrator.predict_interval(160_000.0, None)

    assert 0 < lower_cheap <= 10_000.0 <= upper_cheap
    assert 0 < lower_expensive <= 160_000.0 <= upper_expensive
    assert (upper_cheap - lower_cheap) < (upper_expensive - lower_expensive)
    with pytest.raises(ValueError):
        calibrator.predict_interval(0.0, None)
