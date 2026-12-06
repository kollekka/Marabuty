"""Wspólny kontrakt cech i pipeline modelu odniesienia Ridge.

Moduł jest używany przez ``scripts/compare_methods.py`` i analizę ważności
cech. Model produkcyjny LightGBM ma osobny kontrakt w ``app/features.py``.
Nie jest importowany przez API w czasie żądania; runtime ładuje gotowy
artefakt joblib.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from app.features import (
    RIDGE_CATEGORICAL_FEATURES,
    RIDGE_FEATURES,
    RIDGE_NUMERIC_FEATURES,
)

TARGET = "price_pln"

# Zestaw cech modelu odniesienia Ridge. Model produkcyjny korzysta z
# ``MODEL_FEATURES`` z ``app/features.py``.
NUMERIC_FEATURES = list(RIDGE_NUMERIC_FEATURES)
CATEGORICAL_FEATURES = list(RIDGE_CATEGORICAL_FEATURES)

if NUMERIC_FEATURES + CATEGORICAL_FEATURES != RIDGE_FEATURES:
    raise RuntimeError("lista cech w app/modeling.py nie zgadza się z RIDGE_FEATURES")

REQUIRED_COLUMNS = [TARGET, *RIDGE_FEATURES]


def build_pipeline(
    alpha: float = 1.0,
    *,
    sparse_output: bool = False,
    scale_numeric: bool = False,
) -> Pipeline:
    """Pipeline: imputacja i kodowanie dopasowane tylko na train.

    ``sparse_output=True`` jest potrzebne dla pełnego zbioru, gdzie one-hot
    encoding może mieć tysiące kolumn. Ridge obsługuje macierze rzadkie.

    ``scale_numeric=True`` dodaje standaryzację cech liczbowych. Dla pełnego
    zbioru jest ona potrzebna, bo bez niej współczynnik roku w połączeniu z
    rzadkimi markami potrafi ekstrapolować prognozę poza skalę cen. Wyniki
    historyczne Lab 4 pozostają liczone bez skalera (``False``), żeby nie
    zmieniać zapisanych metryk.
    """
    numeric_steps: list[tuple[str, object]] = [
        ("imputer", SimpleImputer(strategy="median"))
    ]
    if scale_numeric:
        numeric_steps.append(("scaler", StandardScaler()))
    numeric = Pipeline(numeric_steps)
    categorical = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="most_frequent")),
            (
                "onehot",
                OneHotEncoder(
                    handle_unknown="ignore",
                    min_frequency=2,
                    sparse_output=sparse_output,
                ),
            ),
        ]
    )
    preprocess = ColumnTransformer(
        [
            ("num", numeric, NUMERIC_FEATURES),
            ("cat", categorical, CATEGORICAL_FEATURES),
        ],
        sparse_threshold=0.3 if sparse_output else 1.0,
    )
    return Pipeline([("preprocess", preprocess), ("ridge", Ridge(alpha=alpha))])


def compute_metrics(actual: np.ndarray, predicted: np.ndarray) -> dict[str, float]:
    """Liczy MAE, RMSE, R^2 i MAPE bezpośrednio ze wzorów."""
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


def point_predictions(pipeline: Pipeline, features: pd.DataFrame) -> np.ndarray:
    """Zwraca prognozy w PLN, przycinając teoretycznie niedodatnie wartości."""
    predictions = np.expm1(pipeline.predict(features[RIDGE_FEATURES].copy()))
    return np.clip(predictions, 1.0, None)


def baseline_predictions(train: pd.DataFrame, test: pd.DataFrame) -> np.ndarray:
    """Mediana z train dla make+model, potem make, na końcu mediana globalna."""
    global_median = float(train[TARGET].median())
    pair_median = train.groupby(["make", "model"])[TARGET].median()
    make_median = train.groupby("make")[TARGET].median()

    pair_index = pd.MultiIndex.from_frame(test[["make", "model"]])
    predictions = pd.Series(
        pair_median.reindex(pair_index).to_numpy(dtype=float), index=test.index
    )
    predictions = predictions.fillna(test["make"].map(make_median).astype(float))
    predictions = predictions.fillna(global_median)
    return predictions.to_numpy(dtype=float)
