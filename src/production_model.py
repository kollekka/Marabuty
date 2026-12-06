"""Trening produkcyjnego modelu LightGBM i kalibratora przedziału.

Model uczy się na ``log1p(price_pln)`` i korzysta z 17 cech: parametrów auta
oraz sześciu flag stanu/historii. Kategorie są przekazywane do LightGBM jako
``pandas.Categorical``; artefakt zapisuje mapę kategorii i domyślne wartości
liczbowe, dzięki czemu runtime nie musi znać szczegółów treningu.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Sequence

import lightgbm as lgb
import numpy as np
import pandas as pd

from app.features import (
    CATEGORICAL_FEATURES,
    CONDITION_FLAGS,
    MODEL_FEATURES,
    NUMERIC_FEATURES,
)
from app.interval import MondrianLogConformalCalibrator
from src.data_loader import DataValidationError
from src.model import regression_metrics, split_dataset

TARGET = "price_pln"
MIN_ROWS = 20

DEFAULT_PARAMS: dict[str, Any] = {
    "n_estimators": 8000,
    "learning_rate": 0.03,
    "num_leaves": 63,
    "max_depth": -1,
    "min_child_samples": 20,
    "subsample": 0.8,
    "subsample_freq": 1,
    "colsample_bytree": 0.8,
    "reg_lambda": 1.0,
    "max_cat_threshold": 64,
    "cat_smooth": 10.0,
    "random_state": 42,
    "n_jobs": -1,
    "verbose": -1,
}


@dataclass
class LightGBMPriceModel:
    """Model LightGBM z zapisanymi kategoriami i domyślnymi wartościami."""

    model: Any
    categories: dict[str, list[str]]
    numeric_defaults: dict[str, float]

    def predict(self, frame: pd.DataFrame) -> np.ndarray:
        matrix = frame.reindex(columns=MODEL_FEATURES).copy()
        for column in NUMERIC_FEATURES:
            values = pd.to_numeric(matrix[column], errors="coerce").astype(float)
            if not math.isfinite(self.numeric_defaults[column]):
                raise ValueError(f"brak domyślnej wartości dla kolumny {column}")
            matrix[column] = values.fillna(self.numeric_defaults[column])
        for column in CATEGORICAL_FEATURES:
            values = matrix[column].astype("string").fillna("Nieznana").astype(str)
            matrix[column] = pd.Categorical(values, categories=self.categories[column])
        return np.asarray(self.model.predict(matrix), dtype=float)


@dataclass(frozen=True)
class TrainingResult:
    model: LightGBMPriceModel
    calibrator: MondrianLogConformalCalibrator
    metrics: dict[str, float]
    n_train: int
    n_calibration: int
    n_test: int
    best_iteration: int
    params: dict[str, Any]


def validate_training_frame(df: pd.DataFrame) -> pd.DataFrame:
    missing_columns = [
        column for column in [TARGET, "new_used", *MODEL_FEATURES] if column not in df.columns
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

    for column in CONDITION_FLAGS:
        values = pd.to_numeric(df[column], errors="coerce")
        if values.isna().any() or not values.isin([0, 1]).all():
            raise DataValidationError(f"Kolumna {column} musi zawierać wyłącznie wartości 0/1")
    return df


def _prepare_matrix(
    frame: pd.DataFrame,
    categories: dict[str, list[str]] | None = None,
) -> tuple[pd.DataFrame, dict[str, list[str]]]:
    matrix = frame[MODEL_FEATURES].copy()
    for column in NUMERIC_FEATURES:
        matrix[column] = pd.to_numeric(matrix[column], errors="coerce").astype(float)
    for column in CATEGORICAL_FEATURES:
        values = matrix[column].astype("string").fillna("Nieznana").astype(str)
        if categories is None:
            values = pd.Categorical(values, categories=sorted(values.unique()))
        else:
            values = pd.Categorical(values, categories=categories[column])
        matrix[column] = values

    if categories is None:
        categories = {
            column: list(matrix[column].cat.categories) for column in CATEGORICAL_FEATURES
        }
    return matrix, categories


def train_bundle(
    df: pd.DataFrame,
    *,
    coverage: float = 0.8,
    seed: int = 42,
    calibration_size: float = 0.15,
    test_size: float = 0.15,
    params: dict[str, Any] | None = None,
) -> TrainingResult:
    """Trenuje LightGBM, kalibruje przedział i raportuje metryki na teście."""

    validate_training_frame(df)
    train, calibration, test = split_dataset(
        df,
        seed=seed,
        calibration_size=calibration_size,
        test_size=test_size,
    )

    X_train, categories = _prepare_matrix(train)
    X_calibration, _ = _prepare_matrix(calibration, categories)
    X_test, _ = _prepare_matrix(test, categories)

    y_train = np.log1p(train[TARGET].to_numpy(dtype=float))
    y_calibration = np.log1p(calibration[TARGET].to_numpy(dtype=float))

    effective_params = {**DEFAULT_PARAMS, **(params or {})}
    effective_params["random_state"] = seed
    model = lgb.LGBMRegressor(**effective_params)
    model.fit(
        X_train,
        y_train,
        eval_set=[(X_calibration, y_calibration)],
        eval_metric="rmse",
        categorical_feature=list(CATEGORICAL_FEATURES),
        callbacks=[lgb.early_stopping(150, verbose=False)],
    )
    best_iteration = int(model.best_iteration_ or effective_params["n_estimators"])

    calibration_predictions = np.clip(
        np.expm1(model.predict(X_calibration)), 1.0, None
    )
    test_predictions = np.clip(np.expm1(model.predict(X_test)), 1.0, None)
    actual_test = test[TARGET].to_numpy(dtype=float)
    actual_calibration = calibration[TARGET].to_numpy(dtype=float)

    calibrator = MondrianLogConformalCalibrator.fit(
        actual_calibration,
        calibration_predictions,
        coverage=coverage,
    )

    metrics = regression_metrics(actual_test, test_predictions)
    interval_predictions = np.array(
        [
            calibrator.predict_interval(value, None)
            for value in test_predictions
        ]
    )
    covered = (actual_test >= interval_predictions[:, 0]) & (
        actual_test <= interval_predictions[:, 1]
    )
    widths = interval_predictions[:, 1] - interval_predictions[:, 0]
    metrics["interval_coverage_empirical"] = float(np.mean(covered))
    metrics["interval_mean_width_pln"] = float(np.mean(widths))
    metrics["interval_median_width_pln"] = float(np.median(widths))

    numeric_defaults = {
        column: float(pd.to_numeric(train[column], errors="coerce").median())
        for column in NUMERIC_FEATURES
    }
    for column in CONDITION_FLAGS:
        numeric_defaults[column] = 0.0

    wrapper = LightGBMPriceModel(
        model=model,
        categories=categories,
        numeric_defaults=numeric_defaults,
    )
    return TrainingResult(
        model=wrapper,
        calibrator=calibrator,
        metrics=metrics,
        n_train=len(train),
        n_calibration=len(calibration),
        n_test=len(test),
        best_iteration=best_iteration,
        params=effective_params,
    )


def bundle_for_joblib(result: TrainingResult) -> dict[str, Any]:
    return {
        "pipeline": result.model,
        "interval_calibrator": result.calibrator,
        "features": list(MODEL_FEATURES),
        "numeric_features": list(NUMERIC_FEATURES),
        "categorical_features": list(CATEGORICAL_FEATURES),
    }
