"""Trening modelu odniesienia Ridge i kalibratora przedziału.

Pipeline jest dopasowany na ``log1p(price_pln)`` i zapisuje prognozę w tej
samej skali; ``app.runtime`` odwraca ją przez ``expm1``. Kalibrator przedziału
jest dopasowany na osobnym zbiorze kalibracyjnym, więc nie widzi zbioru
testowego. Zestaw i kolejność cech pochodzą z ``app.features.RIDGE_FEATURES``.
Model produkcyjny LightGBM jest trenowany w ``src/production_model.py``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from app.interval import SplitConformalCalibrator
from app.features import RIDGE_FEATURES

from src.data_loader import DataValidationError

TARGET = "price_pln"

NUMERIC_FEATURES = ["year", "mileage_km", "engine_cc", "engine_power_km"]
CATEGORICAL_FEATURES = [feature for feature in RIDGE_FEATURES if feature not in NUMERIC_FEATURES]

MIN_ROWS = 20


@dataclass(frozen=True)
class TrainingResult:
    pipeline: Pipeline
    calibrator: SplitConformalCalibrator
    metrics: dict[str, float]
    n_train: int
    n_calibration: int
    n_test: int


def build_pipeline(alpha: float = 1.0) -> Pipeline:
    """Preprocessing dopasowany tylko na train + Ridge na log1p(price_pln)."""

    numeric = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    categorical = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="most_frequent")),
            (
                "onehot",
                OneHotEncoder(
                    handle_unknown="ignore",
                    min_frequency=2,
                    sparse_output=True,
                ),
            ),
        ]
    )
    preprocess = ColumnTransformer(
        [
            ("num", numeric, NUMERIC_FEATURES),
            ("cat", categorical, CATEGORICAL_FEATURES),
        ]
    )
    return Pipeline(
        [
            ("preprocess", preprocess),
            ("ridge", Ridge(alpha=alpha, solver="lsqr")),
        ]
    )


def validate_training_frame(df: pd.DataFrame) -> pd.DataFrame:
    missing_columns = [
        column for column in [TARGET, *RIDGE_FEATURES] if column not in df.columns
    ]
    if missing_columns:
        raise DataValidationError(f"Brak kolumn do treningu: {', '.join(missing_columns)}")
    if len(df) < MIN_ROWS:
        raise DataValidationError(
            f"Za mało rekordów do treningu: {len(df)}, wymagane co najmniej {MIN_ROWS}"
        )

    prices = pd.to_numeric(df[TARGET], errors="coerce")
    if prices.isna().any() or not np.isfinite(prices.to_numpy(dtype=float)).all():
        raise DataValidationError("Kolumna price_pln zawiera braki lub wartości nieskończone")
    if (prices <= 0).any():
        raise DataValidationError("Kolumna price_pln zawiera ceny niedodatnie")

    used = df["new_used"].astype("string").str.strip()
    if (used != "Używane").any():
        outside = int((used != "Używane").sum())
        raise DataValidationError(
            f"Zbiór treningowy zawiera {outside} rekordów spoza zakresu Używane"
        )
    return df


def split_dataset(
    df: pd.DataFrame,
    *,
    seed: int = 42,
    calibration_size: float = 0.15,
    test_size: float = 0.15,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    if not 0 < test_size < 1:
        raise ValueError("test_size musi być w przedziale (0, 1)")
    if not 0 < calibration_size < 1 - test_size:
        raise ValueError("calibration_size musi być w przedziale (0, 1 - test_size)")

    train_and_calibration, test = train_test_split(
        df, test_size=test_size, random_state=seed, shuffle=True
    )
    calibration_share = calibration_size / (1 - test_size)
    train, calibration = train_test_split(
        train_and_calibration, test_size=calibration_share, random_state=seed, shuffle=True
    )

    for name, frame in (
        ("train", train),
        ("calibration", calibration),
        ("test", test),
    ):
        if len(frame) < 2:
            raise DataValidationError(f"Zbiór {name} ma {len(frame)} wiersze; wymagane co najmniej 2")
    return train.reset_index(drop=True), calibration.reset_index(drop=True), test.reset_index(drop=True)


def regression_metrics(actual: np.ndarray, predicted: np.ndarray) -> dict[str, float]:
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    errors = actual - predicted

    mae = float(np.mean(np.abs(errors)))
    rmse = float(np.sqrt(np.mean(errors**2)))
    ss_res = float(np.sum(errors**2))
    ss_tot = float(np.sum((actual - actual.mean()) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")

    positive = actual > 0
    mape = (
        float(np.mean(np.abs(errors[positive] / actual[positive])) * 100)
        if positive.any()
        else float("nan")
    )
    return {"mae_pln": mae, "rmse_pln": rmse, "r2": r2, "mape_pct": mape}


def train_bundle(
    df: pd.DataFrame,
    *,
    alpha: float = 1.0,
    coverage: float = 0.8,
    seed: int = 42,
    calibration_size: float = 0.15,
    test_size: float = 0.15,
) -> TrainingResult:
    """Trenuje pipeline, kalibruje przedział i ocenia wynik na teście."""

    validate_training_frame(df)
    train, calibration, test = split_dataset(
        df,
        seed=seed,
        calibration_size=calibration_size,
        test_size=test_size,
    )

    pipeline = build_pipeline(alpha=alpha)
    pipeline.fit(
        train[RIDGE_FEATURES],
        np.log1p(train[TARGET].to_numpy(dtype=float)),
    )

    calibration_predictions = np.expm1(pipeline.predict(calibration[RIDGE_FEATURES]))
    calibration_predictions = np.clip(calibration_predictions, 1.0, None)
    calibrator = SplitConformalCalibrator.fit(
        calibration[TARGET].to_numpy(dtype=float),
        calibration_predictions,
        coverage=coverage,
    )

    test_predictions = np.expm1(pipeline.predict(test[RIDGE_FEATURES]))
    test_predictions = np.clip(test_predictions, 1.0, None)
    actual = test[TARGET].to_numpy(dtype=float)

    metrics = regression_metrics(actual, test_predictions)
    interval_predictions = np.array(
        [calibrator.predict_interval(value, test[RIDGE_FEATURES]) for value in test_predictions]
    )
    covered = (actual >= interval_predictions[:, 0]) & (actual <= interval_predictions[:, 1])
    metrics["interval_coverage_empirical"] = float(np.mean(covered))
    metrics["interval_mean_width_pln"] = float(
        np.mean(interval_predictions[:, 1] - interval_predictions[:, 0])
    )

    return TrainingResult(
        pipeline=pipeline,
        calibrator=calibrator,
        metrics=metrics,
        n_train=len(train),
        n_calibration=len(calibration),
        n_test=len(test),
    )


def bundle_for_joblib(result: TrainingResult) -> dict[str, Any]:
    return {
        "pipeline": result.pipeline,
        "interval_calibrator": result.calibrator,
    }
