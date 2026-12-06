"""Test integracyjny głównego przepływu UC-01 (T-07–T-09).

Przepływ z Lab 6: odczyt pliku wejściowego, obliczenie prognozy przez
prawdziwy artefakt ``models/price-lightgbm.joblib`` i zapis wyniku do JSON.
Wszystkie pliki powstają w ``tmp_path``; test nie zapisuje niczego w
``results/`` ani w katalogu robocznym.

Oczekiwana prognoza pochodzi z dokumentacji (``docs/implementation.md``,
sekcja 1), a nie z obliczenia wykonanego w teście. Test jest kontrolą
regresji dla wersji artefaktu ``lgbm-used-v1``.
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path

import pytest

from src.main import main


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REAL_MODEL_DIR = PROJECT_ROOT / "models"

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

# Wartości z docs/implementation.md (sekcja 1) dla żądania powyżej
# i artefaktu lgbm-used-v1; nie są wyliczane w teście.
EXPECTED_ESTIMATE_PLN = 71_547.45
EXPECTED_LOWER_PLN = 61_257.85
EXPECTED_UPPER_PLN = 83_565.38


@pytest.fixture()
def model_dir(tmp_path: Path) -> Path:
    """Kopia prawdziwego artefaktu w katalogu tymczasowym."""

    source_model = REAL_MODEL_DIR / "price-lightgbm.joblib"
    source_manifest = REAL_MODEL_DIR / "manifest.json"
    if not source_model.is_file() or not source_manifest.is_file():
        pytest.skip("brak models/price-lightgbm.joblib lub models/manifest.json")

    destination = tmp_path / "model"
    destination.mkdir()
    shutil.copy2(source_model, destination / source_model.name)
    shutil.copy2(source_manifest, destination / source_manifest.name)
    return destination


def write_request(path: Path, request: dict[str, object] | None = None) -> None:
    path.write_text(
        json.dumps(request or VALID_REQUEST, ensure_ascii=False),
        encoding="utf-8",
    )


def read_payload(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def test_t07_export_flow_writes_result_with_value_unit_and_parameters(
    tmp_path: Path, model_dir: Path
) -> None:
    """T-07: odczyt -> obliczenie -> zapis; kontrola zawartości wyniku."""

    input_path = tmp_path / "request.json"
    output_path = tmp_path / "forecast.json"
    write_request(input_path)

    code = main(
        [
            "--input",
            str(input_path),
            "--output",
            str(output_path),
            "--model-dir",
            str(model_dir),
        ]
    )

    assert code == 0
    assert output_path.is_file()
    assert not (tmp_path / "forecast.json.tmp").exists()

    payload = read_payload(output_path)
    assert payload["schema_version"] == "1.0"
    assert payload["input"] == VALID_REQUEST

    result = payload["result"]
    estimate = result["estimated_price_pln"]
    lower = result["prediction_interval_pln"]["lower"]
    upper = result["prediction_interval_pln"]["upper"]

    assert estimate == pytest.approx(EXPECTED_ESTIMATE_PLN, abs=0.01)
    assert lower == pytest.approx(EXPECTED_LOWER_PLN, abs=0.01)
    assert upper == pytest.approx(EXPECTED_UPPER_PLN, abs=0.01)
    assert 0 < lower <= estimate <= upper

    assert result["asking_price_pln"] == VALID_REQUEST["asking_price_pln"]
    assert result["comparison"] == "around_estimate"
    assert result["currency"] == "PLN"
    assert result["method"] == "lightgbm_log_target"
    assert result["model_version"] == "lgbm-used-v1"
    assert result["data_version"] == "otomoto-2026-11-01"

    generated_at = payload["generated_at"]
    assert generated_at.endswith("Z")
    datetime.strptime(generated_at, "%Y-%m-%dT%H:%M:%SZ")

    # Zapis w UTF-8 zachowuje polskie znaki bez mojibake.
    raw_text = output_path.read_text(encoding="utf-8")
    assert "Napęd na przednie koła" in raw_text
    assert "\\u" not in raw_text


def test_t08_invalid_input_does_not_create_result(
    tmp_path: Path, model_dir: Path
) -> None:
    """T-08: błąd walidacji wejścia nie tworzy nowego pliku wyniku."""

    input_path = tmp_path / "request.json"
    output_path = tmp_path / "forecast.json"
    invalid = {**VALID_REQUEST, "gearbox": "Półautomatyczna"}
    write_request(input_path, invalid)

    code = main(
        [
            "--input",
            str(input_path),
            "--output",
            str(output_path),
            "--model-dir",
            str(model_dir),
        ]
    )

    assert code == 1
    assert not output_path.exists()
    assert not (tmp_path / "forecast.json.tmp").exists()


def test_t09_missing_model_does_not_create_result(tmp_path: Path) -> None:
    """T-09: brak artefaktu kończy się błędem i nie pozostawia wyniku."""

    input_path = tmp_path / "request.json"
    output_path = tmp_path / "forecast.json"
    write_request(input_path)

    code = main(
        [
            "--input",
            str(input_path),
            "--output",
            str(output_path),
            "--model-dir",
            str(tmp_path / "brak-modelu"),
        ]
    )

    assert code == 1
    assert not output_path.exists()
    assert not (tmp_path / "forecast.json.tmp").exists()
