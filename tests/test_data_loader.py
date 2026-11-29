from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.data_loader import DataValidationError, load_dataset, validate_dataset

SAMPLE_PATH = Path("data/processed/sample-clean.csv")


@pytest.fixture()
def sample() -> pd.DataFrame:
    return pd.read_csv(SAMPLE_PATH, encoding="utf-8-sig", low_memory=False)


def write_csv(tmp_path: Path, df: pd.DataFrame, name: str = "input.csv") -> Path:
    path = tmp_path / name
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def test_loads_valid_processed_sample() -> None:
    df = load_dataset(SAMPLE_PATH)

    assert len(df) == 25
    assert len(df.columns) == 81
    assert df["price_pln"].between(1_000, 5_000_000).all()
    assert df["created_at"].astype("string").str.match(r"^\d{4}-\d{2}-\d{2}T").all()


def test_missing_file_raises_clear_error(tmp_path: Path) -> None:
    with pytest.raises(DataValidationError, match="Nie znaleziono pliku"):
        load_dataset(tmp_path / "nie-ma.csv")


def test_missing_required_column_raises(tmp_path: Path, sample: pd.DataFrame) -> None:
    path = write_csv(tmp_path, sample.drop(columns=["mileage_km"]))

    with pytest.raises(DataValidationError, match="mileage_km"):
        load_dataset(path)


def test_text_in_numeric_column_raises(tmp_path: Path, sample: pd.DataFrame) -> None:
    broken = sample.copy()
    broken["price_pln"] = broken["price_pln"].astype(object)
    broken.loc[0, "price_pln"] = "nie liczba"
    path = write_csv(tmp_path, broken)

    with pytest.raises(DataValidationError, match="price_pln.*nieliczbow"):
        load_dataset(path)


def test_missing_numeric_value_raises_and_is_not_filled(
    tmp_path: Path, sample: pd.DataFrame
) -> None:
    broken = sample.copy()
    broken.loc[1, "engine_cc"] = None
    path = write_csv(tmp_path, broken)

    with pytest.raises(DataValidationError, match="engine_cc.*braków"):
        load_dataset(path)


def test_negative_price_raises(tmp_path: Path, sample: pd.DataFrame) -> None:
    broken = sample.copy()
    broken.loc[2, "price_pln"] = -1
    path = write_csv(tmp_path, broken)

    with pytest.raises(DataValidationError, match="price_pln.*poza zakresem"):
        load_dataset(path)


def test_invalid_date_raises(tmp_path: Path, sample: pd.DataFrame) -> None:
    broken = sample.copy()
    broken.loc[3, "created_at"] = "2026-13-40T99:99:99Z"
    path = write_csv(tmp_path, broken)

    with pytest.raises(DataValidationError, match="created_at.*niepoprawnych dat"):
        load_dataset(path)


def test_date_outside_snapshot_window_raises(tmp_path: Path, sample: pd.DataFrame) -> None:
    broken = sample.copy()
    broken.loc[4, "created_at"] = "2027-01-01T00:00:00Z"
    path = write_csv(tmp_path, broken)

    with pytest.raises(DataValidationError, match="dat po 2026-11-03"):
        load_dataset(path, max_created_at="2026-11-03T23:59:59Z")


def test_duplicate_id_raises(tmp_path: Path, sample: pd.DataFrame) -> None:
    broken = sample.copy()
    broken.loc[5, "id"] = broken.loc[0, "id"]
    path = write_csv(tmp_path, broken)

    with pytest.raises(DataValidationError, match="id.*duplikat"):
        load_dataset(path)


def test_ordered_dates_check_is_opt_in(sample: pd.DataFrame) -> None:
    with pytest.raises(DataValidationError, match="nie jest uporządkowana"):
        validate_dataset(sample, require_ordered_dates=True)

    ordered = sample.sort_values("created_at").reset_index(drop=True)
    assert validate_dataset(ordered, require_ordered_dates=True) is ordered


def test_empty_dataframe_raises(sample: pd.DataFrame) -> None:
    with pytest.raises(DataValidationError, match="żadnych rekordów"):
        validate_dataset(sample.iloc[0:0])


def test_loader_does_not_modify_valid_data(sample: pd.DataFrame) -> None:
    result = validate_dataset(sample)

    assert result is sample
    assert result.equals(sample)
