from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.runtime import ModelNotReady, RuntimePrediction
from src.main import main


VALID_REQUEST = {
    "make": "Toyota",
    "model": "Corolla",
    "year": 2020,
    "mileage_km": 65_000,
    "engine_cc": 1_798,
    "engine_power_km": 122,
    "fuel_type": "Hybryda",
    "gearbox": "Automatyczna",
    "transmission": "Na przednie koła",
    "body_type": "Kompakt",
    "region": "Mazowieckie",
    "asking_price_pln": 64_000,
}


class FakeRuntime:
    def __init__(self, prediction: RuntimePrediction | None = None) -> None:
        self.prediction = prediction or RuntimePrediction(
            estimated_price_pln=62_500.0,
            lower_pln=57_000.0,
            upper_pln=69_000.0,
            method="ridge_log_linear",
            model_version="ridge-used-test",
            data_version="test-data-v1",
        )
        self.received_features: dict[str, object] | None = None

    def predict(self, vehicle_features: dict[str, object]) -> RuntimePrediction:
        self.received_features = vehicle_features
        return self.prediction


def write_request(path: Path, request: dict[str, object] | None = None) -> None:
    path.write_text(
        json.dumps(request or VALID_REQUEST, ensure_ascii=False),
        encoding="utf-8",
    )


def test_main_exports_prediction_with_input_and_units(tmp_path: Path) -> None:
    input_path = tmp_path / "request.json"
    output_path = tmp_path / "forecast.json"
    write_request(input_path)
    runtime = FakeRuntime()

    code = main(
        ["--input", str(input_path), "--output", str(output_path)],
        runtime_factory=lambda model_dir: runtime,
    )

    assert code == 0
    payload = json.loads(output_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "1.0"
    assert payload["input"] == VALID_REQUEST
    assert payload["result"] == {
        "estimated_price_pln": 62_500.0,
        "prediction_interval_pln": {"lower": 57_000.0, "upper": 69_000.0},
        "asking_price_pln": 64_000.0,
        "comparison": "around_estimate",
        "currency": "PLN",
        "method": "ridge_log_linear",
        "model_version": "ridge-used-test",
        "data_version": "test-data-v1",
    }
    assert runtime.received_features is not None
    assert "asking_price_pln" not in runtime.received_features
    assert runtime.received_features["make"] == "Toyota"


def test_main_rejects_invalid_input_without_creating_output(tmp_path: Path) -> None:
    input_path = tmp_path / "request.json"
    output_path = tmp_path / "forecast.json"
    invalid = dict(VALID_REQUEST)
    del invalid["model"]
    write_request(input_path, invalid)

    code = main(
        ["--input", str(input_path), "--output", str(output_path)],
        runtime_factory=lambda model_dir: FakeRuntime(),
    )

    assert code == 1
    assert not output_path.exists()


def test_main_does_not_overwrite_existing_result_without_force(tmp_path: Path) -> None:
    input_path = tmp_path / "request.json"
    output_path = tmp_path / "forecast.json"
    write_request(input_path)
    output_path.write_text("stary wynik", encoding="utf-8")

    code = main(
        ["--input", str(input_path), "--output", str(output_path)],
        runtime_factory=lambda model_dir: FakeRuntime(),
    )

    assert code == 1
    assert output_path.read_text(encoding="utf-8") == "stary wynik"


def test_main_overwrites_with_force(tmp_path: Path) -> None:
    input_path = tmp_path / "request.json"
    output_path = tmp_path / "forecast.json"
    write_request(input_path)
    output_path.write_text("stary wynik", encoding="utf-8")

    code = main(
        ["--input", str(input_path), "--output", str(output_path), "--force"],
        runtime_factory=lambda model_dir: FakeRuntime(),
    )

    assert code == 0
    assert json.loads(output_path.read_text(encoding="utf-8"))["result"][
        "estimated_price_pln"
    ] == 62_500.0


def test_main_accepts_utf8_bom(tmp_path: Path) -> None:
    input_path = tmp_path / "request-bom.json"
    output_path = tmp_path / "forecast-bom.json"
    input_path.write_text(
        json.dumps(VALID_REQUEST, ensure_ascii=False),
        encoding="utf-8-sig",
    )

    code = main(
        ["--input", str(input_path), "--output", str(output_path)],
        runtime_factory=lambda model_dir: FakeRuntime(),
    )

    assert code == 0
    payload = json.loads(output_path.read_text(encoding="utf-8"))
    assert payload["result"]["estimated_price_pln"] == 62_500.0


def test_main_reports_missing_model_without_output(tmp_path: Path) -> None:
    input_path = tmp_path / "request.json"
    output_path = tmp_path / "forecast.json"
    write_request(input_path)

    def missing_model(model_dir: Path):
        raise ModelNotReady("brak models/price-lightgbm.joblib")

    code = main(
        ["--input", str(input_path), "--output", str(output_path)],
        runtime_factory=missing_model,
    )

    assert code == 1
    assert not output_path.exists()


def test_main_reports_missing_input_file(tmp_path: Path) -> None:
    output_path = tmp_path / "forecast.json"

    code = main(
        ["--input", str(tmp_path / "brak.json"), "--output", str(output_path)],
        runtime_factory=lambda model_dir: FakeRuntime(),
    )

    assert code == 1
    assert not output_path.exists()
