"""Testy logiki wyceny dla planu A: T-01–T-06.

Oczekiwania pochodzą z ``docs/experiment.md``, ``docs/architecture.md`` i
``docs/implementation.md`` (patrz ``docs/tests.md``), a nie z aktualnego
wyniku funkcji.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd
import pytest
from sklearn.model_selection import train_test_split

from app.modeling import MODEL_FEATURES
from app.runtime import RuntimePrediction
from src.main import main
from src.method import forecast

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = REPO_ROOT / "data" / "processed" / "sample-clean.csv"
ROW_INDEX = 8
EXPECTED_PRICE_PLN = 10_932.13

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
    def predict(self, vehicle_features: dict[str, object]) -> RuntimePrediction:
        return RuntimePrediction(
            estimated_price_pln=62_500.0,
            lower_pln=57_000.0,
            upper_pln=69_000.0,
            method="ridge_log_linear",
            model_version="ridge-used-test",
            data_version="test-data-v1",
        )


@pytest.fixture(scope="module")
def lab4_split() -> tuple[pd.DataFrame, pd.DataFrame]:
    data = pd.read_csv(DATA_PATH, encoding="utf-8-sig")
    train, test = train_test_split(data, test_size=0.2, random_state=42, shuffle=True)
    assert len(train) == 20
    assert ROW_INDEX in test.index
    return train, test


@pytest.fixture(scope="module")
def vehicle(lab4_split: tuple[pd.DataFrame, pd.DataFrame]) -> dict[str, object]:
    _, test = lab4_split
    return test.loc[ROW_INDEX, MODEL_FEATURES].to_dict()


def test_t01_forecast_matches_manual_lab4_result(
    lab4_split: tuple[pd.DataFrame, pd.DataFrame], vehicle: dict[str, object]
) -> None:
    train, _ = lab4_split

    result = forecast(train, vehicle)

    assert result == pytest.approx(EXPECTED_PRICE_PLN, abs=0.01)


def test_t02_minimum_history_is_accepted(
    lab4_split: tuple[pd.DataFrame, pd.DataFrame], vehicle: dict[str, object]
) -> None:
    train, _ = lab4_split

    result = forecast(train, vehicle, min_rows=20)

    assert math.isfinite(result)
    assert result > 0


def test_t03_history_below_minimum_is_rejected(
    lab4_split: tuple[pd.DataFrame, pd.DataFrame], vehicle: dict[str, object]
) -> None:
    train, _ = lab4_split

    with pytest.raises(ValueError, match="Za krótka historia"):
        forecast(train.iloc[:19], vehicle)


def test_t04_empty_history_is_rejected(
    lab4_split: tuple[pd.DataFrame, pd.DataFrame], vehicle: dict[str, object]
) -> None:
    train, _ = lab4_split

    with pytest.raises(ValueError, match="Historia jest pusta"):
        forecast(train.iloc[:0], vehicle)


@pytest.mark.parametrize(
    ("year", "message"),
    [
        ("abc", "Pole 'year' musi być liczbą"),
        (1949, "1950-2027"),
    ],
)
def test_t05_invalid_vehicle_value_is_rejected(
    lab4_split: tuple[pd.DataFrame, pd.DataFrame],
    vehicle: dict[str, object],
    year: object,
    message: str,
) -> None:
    train, _ = lab4_split

    with pytest.raises(ValueError, match=message):
        forecast(train, {**vehicle, "year": year})


def test_t06_existing_cli_result_is_not_overwritten(tmp_path: Path) -> None:
    input_path = tmp_path / "request.json"
    output_path = tmp_path / "forecast.json"
    input_path.write_text(json.dumps(VALID_REQUEST), encoding="utf-8")
    output_path.write_text("stary wynik", encoding="utf-8")

    code = main(
        ["--input", str(input_path), "--output", str(output_path)],
        runtime_factory=lambda model_dir: FakeRuntime(),
    )

    assert code == 1
    assert output_path.read_text(encoding="utf-8") == "stary wynik"
