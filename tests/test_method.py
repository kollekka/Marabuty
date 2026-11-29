"""Testy kontraktu metody Ridge z ``docs/experiment.md``.

Wartość oczekiwana dla ``row_index=8`` pochodzi z ręcznego rachunku w
``docs/experiment.md`` (sekcja „Weryfikacja ręczna”): prognoza Ridge wynosi
10 932,13 PLN. Test nie wyznacza oczekiwania z działania funkcji.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
from sklearn.model_selection import train_test_split

from app.modeling import MODEL_FEATURES
from src.method import MIN_HISTORY_ROWS, forecast

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "processed" / "sample-clean.csv"
ROW_INDEX = 8
EXPECTED_PRICE_PLN = 10_932.13


@pytest.fixture(scope="module")
def lab4_split() -> tuple[pd.DataFrame, pd.DataFrame]:
    assert DATA_PATH.is_file(), f"Brak pliku z próbką Lab 4: {DATA_PATH}"
    data = pd.read_csv(DATA_PATH, encoding="utf-8-sig")
    train, test = train_test_split(
        data, test_size=0.2, random_state=42, shuffle=True
    )
    assert len(train) == 20
    assert ROW_INDEX in test.index
    return train, test


@pytest.fixture(scope="module")
def vehicle(lab4_split: tuple[pd.DataFrame, pd.DataFrame]) -> dict[str, object]:
    _, test = lab4_split
    return test.loc[ROW_INDEX, MODEL_FEATURES].to_dict()


def test_forecast_matches_manual_lab4_calculation(
    lab4_split: tuple[pd.DataFrame, pd.DataFrame], vehicle: dict[str, object]
) -> None:
    train, _ = lab4_split
    result = forecast(train, vehicle)
    assert result == pytest.approx(EXPECTED_PRICE_PLN, abs=0.01)


def test_forecast_accepts_minimum_history(
    lab4_split: tuple[pd.DataFrame, pd.DataFrame], vehicle: dict[str, object]
) -> None:
    train, _ = lab4_split
    result = forecast(train.iloc[:MIN_HISTORY_ROWS], vehicle)
    assert result > 0
    assert result == pytest.approx(result)


def test_forecast_rejects_too_short_history(
    lab4_split: tuple[pd.DataFrame, pd.DataFrame], vehicle: dict[str, object]
) -> None:
    train, _ = lab4_split
    with pytest.raises(ValueError, match="Za krótka historia"):
        forecast(train.iloc[: MIN_HISTORY_ROWS - 1], vehicle)


def test_forecast_rejects_empty_history(
    lab4_split: tuple[pd.DataFrame, pd.DataFrame], vehicle: dict[str, object]
) -> None:
    train, _ = lab4_split
    with pytest.raises(ValueError, match="Historia jest pusta"):
        forecast(train.iloc[:0], vehicle)


def test_forecast_rejects_empty_vehicle(
    lab4_split: tuple[pd.DataFrame, pd.DataFrame]
) -> None:
    train, _ = lab4_split
    with pytest.raises(ValueError, match="Puste wejście pojazdu"):
        forecast(train, {})


def test_forecast_rejects_text_price(
    lab4_split: tuple[pd.DataFrame, pd.DataFrame], vehicle: dict[str, object]
) -> None:
    train, _ = lab4_split
    history = train.copy()
    history["price_pln"] = history["price_pln"].astype(object)
    history.loc[history.index[0], "price_pln"] = "abc"
    with pytest.raises(ValueError, match="wartości nieliczbowych"):
        forecast(history, vehicle)


def test_forecast_rejects_negative_price(
    lab4_split: tuple[pd.DataFrame, pd.DataFrame], vehicle: dict[str, object]
) -> None:
    train, _ = lab4_split
    history = train.copy()
    history.loc[history.index[0], "price_pln"] = -1
    with pytest.raises(ValueError, match="cen niedodatnich"):
        forecast(history, vehicle)


def test_forecast_rejects_invalid_vehicle_value(
    lab4_split: tuple[pd.DataFrame, pd.DataFrame], vehicle: dict[str, object]
) -> None:
    train, _ = lab4_split
    invalid = {**vehicle, "year": "abc"}
    with pytest.raises(ValueError, match="Pole 'year' musi być liczbą"):
        forecast(train, invalid)


def test_forecast_does_not_use_target_from_vehicle(
    lab4_split: tuple[pd.DataFrame, pd.DataFrame], vehicle: dict[str, object]
) -> None:
    train, _ = lab4_split
    baseline = forecast(train, vehicle)
    with_target = {**vehicle, "price_pln": 1.0}
    assert forecast(train, with_target) == pytest.approx(baseline, abs=1e-9)
