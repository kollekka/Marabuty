from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

import scripts.train_model as train_module
from scripts.validate_training_data import (
    TrainingDataError,
    main as validate_main,
    validate_training_data,
)


def training_frame(rows: int = 40) -> pd.DataFrame:
    makes = ["Toyota", "Skoda", "Ford", "Opel"]
    models = ["Corolla", "Octavia", "Focus", "Astra"]
    fuels = ["Benzyna", "Diesel", "Hybryda"]
    gearboxes = ["Manualna", "Automatyczna"]
    transmissions = ["Napęd na przednie koła", "Napęd na tylne koła"]
    bodies = ["Hatchback", "Sedan", "Kombi"]
    regions = ["Mazowieckie", "Małopolskie", "Śląskie"]

    return pd.DataFrame(
        {
            "created_at": [
                f"2026-11-{1 + index % 2:02d}T{index % 24:02d}:00:00Z"
                for index in range(rows)
            ],
            "year": [2010 + index % 18 for index in range(rows)],
            "mileage_km": [20_000 + index * 3_000 for index in range(rows)],
            "engine_cc": [1_400 + (index % 5) * 200 for index in range(rows)],
            "engine_power_km": [100 + (index % 6) * 20 for index in range(rows)],
            "make": [makes[index % len(makes)] for index in range(rows)],
            "model": [models[index % len(models)] for index in range(rows)],
            "fuel_type": [fuels[index % len(fuels)] for index in range(rows)],
            "gearbox": [gearboxes[index % len(gearboxes)] for index in range(rows)],
            "transmission": [transmissions[index % len(transmissions)] for index in range(rows)],
            "body_type": [bodies[index % len(bodies)] for index in range(rows)],
            "new_used": ["Używane"] * rows,
            "region": [regions[index % len(regions)] for index in range(rows)],
            "damaged": [int(index % 7 == 0) for index in range(rows)],
            "registered_pl": [int(index % 3 != 0) for index in range(rows)],
            "first_owner": [int(index % 5 == 0) for index in range(rows)],
            "no_accident": [int(index % 2 == 0) for index in range(rows)],
            "service_aso": [int(index % 4 != 0) for index in range(rows)],
            "imported": [int(index % 3 == 1) for index in range(rows)],
            "price_pln": [20_000 + index * 750 for index in range(rows)],
        }
    )


def test_valid_training_frame_passes() -> None:
    frame = training_frame()

    validated = validate_training_data(frame, allow_extra_columns=False)

    assert validated is frame
    assert list(validated.columns) == list(frame.columns)


def test_missing_model_column_is_rejected() -> None:
    frame = training_frame().drop(columns=["mileage_km"])

    with pytest.raises(TrainingDataError, match="Brak wymaganych kolumn: mileage_km"):
        validate_training_data(frame, allow_extra_columns=False)


def test_extra_column_is_rejected_in_strict_mode() -> None:
    frame = training_frame()
    frame["seller_phone"] = "000"

    with pytest.raises(TrainingDataError, match="Nadmiarowe kolumny: seller_phone"):
        validate_training_data(frame, allow_extra_columns=False)


def test_extra_columns_can_be_allowed_for_full_processed_file() -> None:
    frame = training_frame()
    frame["id"] = range(len(frame))

    validated = validate_training_data(frame, allow_extra_columns=True)

    assert "id" in validated.columns


@pytest.mark.parametrize(
    ("column", "value", "message"),
    [
        ("year", 1949, "year"),
        ("mileage_km", -1, "mileage_km"),
        ("engine_cc", 8_001, "engine_cc"),
        ("engine_power_km", 2_001, "engine_power_km"),
        ("price_pln", 0, "price_pln"),
    ],
)
def test_out_of_range_values_are_rejected(
    column: str, value: int, message: str
) -> None:
    frame = training_frame()
    frame.loc[3, column] = value

    with pytest.raises(TrainingDataError, match=message):
        validate_training_data(frame, allow_extra_columns=False)


def test_invalid_new_used_is_rejected() -> None:
    frame = training_frame()
    frame.loc[5, "new_used"] = "Nowość"

    with pytest.raises(TrainingDataError, match="new_used = 'Używane'"):
        validate_training_data(frame, allow_extra_columns=False)


def test_missing_values_are_rejected() -> None:
    frame = training_frame()
    frame.loc[2, "engine_cc"] = None

    with pytest.raises(TrainingDataError, match="Braki wartości w kolumnach: engine_cc"):
        validate_training_data(frame, allow_extra_columns=False)


def test_invalid_created_at_is_rejected() -> None:
    frame = training_frame()
    frame.loc[4, "created_at"] = "nie-data"

    with pytest.raises(TrainingDataError, match="created_at"):
        validate_training_data(frame, allow_extra_columns=False)


def test_chronology_can_be_required() -> None:
    frame = training_frame()
    frame = frame.iloc[::-1].reset_index(drop=True)

    with pytest.raises(TrainingDataError, match="chronologia|uporządkowana"):
        validate_training_data(
            frame,
            allow_extra_columns=False,
            require_chronology=True,
        )


def test_chronology_requires_continuous_days() -> None:
    frame = training_frame(rows=6)
    frame["created_at"] = [
        "2026-11-01T10:00:00Z",
        "2026-11-02T10:00:00Z",
        "2026-11-04T10:00:00Z",
        "2026-11-05T10:00:00Z",
        "2026-11-06T10:00:00Z",
        "2026-11-07T10:00:00Z",
    ]

    with pytest.raises(TrainingDataError, match="nie jest ciągła"):
        validate_training_data(
            frame,
            allow_extra_columns=False,
            require_chronology=True,
        )


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("missing_column", "Brak wymaganych kolumn"),
        ("out_of_range", "poza zakresem"),
        ("invalid_new_used", "new_used = 'Używane'"),
    ],
)
def test_validator_cli_rejects_bad_csv(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], case: str, message: str
) -> None:
    frame = training_frame()
    if case == "missing_column":
        frame = frame.drop(columns=["mileage_km"])
    elif case == "out_of_range":
        frame.loc[0, "year"] = 1949
    else:
        frame.loc[0, "new_used"] = "Nowość"

    path = tmp_path / f"{case}.csv"
    frame.to_csv(path, index=False, encoding="utf-8-sig")

    result = validate_main([str(path)])

    assert result == 1
    assert message in capsys.readouterr().err


def test_training_stops_before_artifact_when_training_validation_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    frame = training_frame(rows=30)
    frame.loc[0, "year"] = 1949
    model_dir = tmp_path / "models"
    metrics_path = tmp_path / "training-metrics.json"

    # Testujemy samo wpięcie walidatora #7 do treningu: loader zwraca ramkę,
    # którą walidator treningowy musi odrzucić przed wywołaniem train_bundle().
    monkeypatch.setattr(train_module, "load_dataset", lambda *args, **kwargs: frame)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "train_model.py",
            "nieistniejacy.csv",
            "--output-dir",
            str(model_dir),
            "--metrics-output",
            str(metrics_path),
        ],
    )

    result = train_module.main()

    assert result == 1
    assert not (model_dir / "price-lightgbm.joblib").exists()
    assert not (model_dir / "manifest.json").exists()
    assert not metrics_path.exists()
