#!/usr/bin/env python3
"""Ranking ważności cech dla trzech metod predykcyjnych (R4).

Porównuje Ridge, las losowy i HistGradientBoosting na tym samym podziale
train/test. Baseline mediany dla ``make``+``model`` pozostaje osobnym punktem
odniesienia i nie ma rankingu cech.

Dla każdej metody używana jest metoda ważności właściwa dla modelu:

- Ridge: zgrupowane standaryzowane współczynniki (suma ``coef^2 * var`` po
  kolumnach one-hot należących do cechy źródłowej),
- las losowy: wbudowana ważność impurity (MDI),
- HistGradientBoosting: permutation importance na podzbiorze testu, mierzona
  wzrostem MAE po przetasowaniu cechy.

Wynik zawiera CSV z rankingiem, CSV z metrykami modeli, wykres PNG i
``run.json`` z parametrami oraz wersją danych. Domyślnie analiza korzysta z
pełnego przetworzonego zbioru aut ``Używane``; dla mniejszej próbki wynik jest
jawnie oznaczony jako ograniczony.

Uruchomienie::

    python scripts/feature_importance.py data/processed/full-2026-11-01.csv \
        --data-version otomoto-2026-11-01 --test-size 0.2 --seed 42
"""

from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OrdinalEncoder

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.modeling import (
    CATEGORICAL_FEATURES,
    RIDGE_FEATURES,
    NUMERIC_FEATURES,
    REQUIRED_COLUMNS,
    TARGET,
    baseline_predictions,
    build_pipeline,
    compute_metrics,
    point_predictions,
)
from app.run_metadata import (
    build_run_metadata,
    infer_data_version,
    make_run_id,
    utc_now,
    write_run,
)

FEATURE_LABELS = {
    "year": "rok produkcji",
    "mileage_km": "przebieg [km]",
    "engine_cc": "pojemność [cm³]",
    "engine_power_km": "moc [KM]",
    "make": "marka",
    "model": "model",
    "fuel_type": "paliwo",
    "gearbox": "skrzynia biegów",
    "transmission": "napęd",
    "body_type": "nadwozie",
    "new_used": "stan pojazdu",
    "region": "region",
}

METHODS = ["ridge", "random_forest", "hist_gradient_boosting"]
IMPORTANCE_METHODS = {
    "ridge": "grouped_standardized_coefficients",
    "random_forest": "impurity_feature_importance",
    "hist_gradient_boosting": "permutation_importance_neg_mae",
}
SAMPLE_LIMIT = 10_000


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Ranking ważności cech dla Ridge, lasu losowego i HistGradientBoosting."
    )
    parser.add_argument("input", type=Path, help="przetworzony CSV z kolumnami modelu")
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("results/feature-importance"),
        help="katalog bazowy runów (domyślnie results/feature-importance)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="konkretny katalog wyniku; domyślnie unikalny podkatalog runu",
    )
    parser.add_argument("--data-version", default=None, help="identyfikator wersji danych")
    parser.add_argument("--run-id", default=None, help="jawny run_id")
    parser.add_argument("--test-size", type=float, default=0.2, help="udział testu (domyślnie 0.2)")
    parser.add_argument("--seed", type=int, default=42, help="ziarno podziału i modeli (domyślnie 42)")
    parser.add_argument("--alpha", type=float, default=1.0, help="kara L2 Ridge (domyślnie 1.0)")
    parser.add_argument("--rf-trees", type=int, default=120, help="liczba drzew lasu (domyślnie 120)")
    parser.add_argument("--rf-depth", type=int, default=14, help="maksymalna głębokość lasu")
    parser.add_argument("--hgb-iterations", type=int, default=200, help="liczba iteracji HistGradientBoosting")
    parser.add_argument(
        "--permutation-repeats",
        type=int,
        default=5,
        help="liczba powtórzeń permutation importance",
    )
    parser.add_argument(
        "--permutation-rows",
        type=int,
        default=20_000,
        help="maksymalna liczba wierszy testu do permutation importance",
    )
    parser.add_argument(
        "--allow-overwrite",
        action="store_true",
        help="pozwól nadpisać istniejący katalog --output-dir",
    )
    return parser.parse_args()


def validate_input(df: pd.DataFrame, test_size: float) -> None:
    missing = [column for column in REQUIRED_COLUMNS if column not in df.columns]
    if missing:
        raise ValueError(f"brak wymaganych kolumn: {', '.join(missing)}")
    if not 0 < test_size < 1:
        raise ValueError("--test-size musi być w przedziale (0, 1)")
    # Braki kategoryczne są dopuszczalne: imputer w pipeline i OrdinalEncoder
    # obsługują je przed dopasowaniem modeli. Braki celu lub cech liczbowych
    # uniemożliwiłyby sensowną ocenę.
    missing_numeric = df[[TARGET, *NUMERIC_FEATURES]].isna().sum()
    if int(missing_numeric.sum()) > 0:
        columns = ", ".join(missing_numeric[missing_numeric > 0].index)
        raise ValueError(f"braki wartości w kolumnach liczbowych: {columns}")
    if (pd.to_numeric(df[TARGET], errors="coerce") <= 0).any():
        raise ValueError("price_pln musi być dodatnie")


def normalize_importance(raw: np.ndarray) -> np.ndarray:
    raw = np.clip(np.asarray(raw, dtype=float), 0.0, None)
    total = float(raw.sum())
    if not np.isfinite(total) or total <= 0:
        return np.full(raw.shape, 100.0 / raw.size)
    return raw / total * 100.0


def feature_rows(
    method: str,
    raw_importance: np.ndarray,
) -> list[dict[str, object]]:
    normalized = normalize_importance(raw_importance)
    order = np.argsort(-normalized)
    rows = []
    for rank, index in enumerate(order, start=1):
        feature = RIDGE_FEATURES[index]
        rows.append(
            {
                "method": method,
                "importance_method": IMPORTANCE_METHODS[method],
                "feature": feature,
                "feature_label": FEATURE_LABELS[feature],
                "importance_pct": float(normalized[index]),
                "importance_raw": float(raw_importance[index]),
                "rank": rank,
            }
        )
    return rows


def ridge_grouped_importance(
    pipeline: object, feature_frame: pd.DataFrame
) -> np.ndarray:
    """Grupuje współczynniki one-hot po cesze źródłowej, ważąc wariancją kolumny."""
    preprocess = pipeline.named_steps["preprocess"]
    coefficients = np.asarray(pipeline.named_steps["ridge"].coef_, dtype=float)
    names = list(preprocess.get_feature_names_out())
    transformed = preprocess.transform(feature_frame[RIDGE_FEATURES])
    if sparse.issparse(transformed):
        mean = np.asarray(transformed.mean(axis=0)).ravel()
        mean_square = np.asarray(transformed.multiply(transformed).mean(axis=0)).ravel()
    else:
        mean = np.asarray(transformed.mean(axis=0)).ravel()
        mean_square = np.asarray((transformed * transformed).mean(axis=0)).ravel()
    variance = np.clip(mean_square - mean**2, 0.0, None)

    grouped = []
    for feature in RIDGE_FEATURES:
        if feature in NUMERIC_FEATURES:
            indices = [index for index, name in enumerate(names) if name == f"num__{feature}"]
        else:
            indices = [
                index
                for index, name in enumerate(names)
                if name.startswith(f"cat__{feature}_")
            ]
        if indices:
            grouped.append(float(np.sum(coefficients[indices] ** 2 * variance[indices])))
        else:
            grouped.append(0.0)
    return np.asarray(grouped, dtype=float)


def fit_ridge(
    train: pd.DataFrame, test: pd.DataFrame, alpha: float
) -> tuple[np.ndarray, np.ndarray]:
    pipeline = build_pipeline(alpha=alpha, sparse_output=True, scale_numeric=True)
    pipeline.fit(train[RIDGE_FEATURES], np.log1p(train[TARGET].to_numpy(dtype=float)))
    predictions = point_predictions(pipeline, test)
    importance = ridge_grouped_importance(pipeline, train)
    return predictions, importance


def make_tree_matrix(
    train: pd.DataFrame, test: pd.DataFrame
) -> tuple[np.ndarray, np.ndarray]:
    encoder = ColumnTransformer(
        [
            ("num", "passthrough", NUMERIC_FEATURES),
            (
                "cat",
                OrdinalEncoder(
                    handle_unknown="use_encoded_value",
                    unknown_value=-1,
                    encoded_missing_value=-1,
                ),
                CATEGORICAL_FEATURES,
            ),
        ]
    )
    train_matrix = encoder.fit_transform(train[RIDGE_FEATURES])
    test_matrix = encoder.transform(test[RIDGE_FEATURES])
    return np.asarray(train_matrix), np.asarray(test_matrix)


def fit_random_forest(
    train_matrix: np.ndarray,
    train_target: np.ndarray,
    test_matrix: np.ndarray,
    *,
    trees: int,
    depth: int,
    seed: int,
) -> tuple[np.ndarray, np.ndarray]:
    model = RandomForestRegressor(
        n_estimators=trees,
        max_depth=depth,
        min_samples_leaf=3,
        n_jobs=-1,
        random_state=seed,
    )
    model.fit(train_matrix, np.log1p(train_target))
    predictions = np.clip(np.expm1(model.predict(test_matrix)), 1.0, None)
    return predictions, np.asarray(model.feature_importances_, dtype=float)


def neg_mae_pln(estimator: object, features: np.ndarray, log_target: np.ndarray) -> float:
    """Scorer permutation importance: ujemne MAE w PLN na skali log1p."""
    predicted_pln = np.clip(np.expm1(estimator.predict(features)), 1.0, None)
    actual_pln = np.expm1(log_target)
    return -float(mean_absolute_error(actual_pln, predicted_pln))


def fit_hist_gradient_boosting(
    train_matrix: np.ndarray,
    train_target: np.ndarray,
    test_matrix: np.ndarray,
    test_target: np.ndarray,
    *,
    iterations: int,
    seed: int,
    permutation_repeats: int,
    permutation_rows: int,
) -> tuple[np.ndarray, np.ndarray]:
    model = HistGradientBoostingRegressor(
        max_iter=iterations,
        learning_rate=0.08,
        max_leaf_nodes=31,
        early_stopping=True,
        validation_fraction=0.1,
        random_state=seed,
    )
    model.fit(train_matrix, np.log1p(train_target))
    predictions = np.clip(np.expm1(model.predict(test_matrix)), 1.0, None)

    rng = np.random.default_rng(seed)
    count = min(len(test_matrix), permutation_rows)
    indices = rng.choice(len(test_matrix), size=count, replace=False)
    result = permutation_importance(
        model,
        test_matrix[indices],
        np.log1p(test_target[indices]),
        scoring=neg_mae_pln,
        n_repeats=permutation_repeats,
        random_state=seed,
        n_jobs=-1,
    )
    return predictions, np.asarray(result.importances_mean, dtype=float)


def importance_frame(rows: list[dict[str, object]]) -> pd.DataFrame:
    frame = pd.DataFrame(rows)
    return frame.sort_values(["method", "rank"]).reset_index(drop=True)


def make_chart(
    importance: pd.DataFrame,
    *,
    data_version: str,
    n_train: int,
    n_test: int,
) -> bytes:
    fig, axes = plt.subplots(1, 3, figsize=(15, 6.5), constrained_layout=True)
    for axis, method in zip(axes, METHODS):
        subset = importance[importance["method"] == method].sort_values(
            "importance_pct", ascending=True
        )
        axis.barh(subset["feature_label"], subset["importance_pct"], color="#3b6ea5")
        axis.set_title(method.replace("_", " "))
        axis.set_xlabel("udział w rankingu [%]")
        axis.set_xlim(0, max(100.0, float(subset["importance_pct"].max()) * 1.15))
        for y, value in enumerate(subset["importance_pct"]):
            axis.text(value + 0.5, y, f"{value:.1f}%", va="center", fontsize=8)
    fig.suptitle(
        f"Ważność cech — {data_version} (train {n_train}, test {n_test})",
        fontsize=13,
    )
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=160)
    plt.close(fig)
    return buffer.getvalue()


def main() -> int:
    args = parse_args()

    if not args.input.is_file():
        print(f"Błąd: nie znaleziono pliku wejściowego: {args.input}", file=sys.stderr)
        return 1

    try:
        df = pd.read_csv(args.input, encoding="utf-8-sig", low_memory=False)
        validate_input(df, args.test_size)
    except Exception as error:
        print(f"Błąd: {error}", file=sys.stderr)
        return 1

    used = df[df["new_used"].astype(str).str.strip() == "Używane"].copy()
    if len(used) < 30:
        print(
            f"Błąd: za mało rekordów Używane: {len(used)}, wymagane co najmniej 30",
            file=sys.stderr,
        )
        return 1

    sample_limited = len(used) < SAMPLE_LIMIT
    if sample_limited:
        print(
            f"Uwaga: analiza na ograniczonej próbce {len(used)} rekordów; "
            "wynik nie jest reprezentatywny dla pełnego zbioru."
        )

    data_version = args.data_version or infer_data_version(args.input)
    run_id = args.run_id or make_run_id()
    output_dir = args.output_dir or (args.output_root / data_version / run_id)

    if output_dir.exists() and not args.allow_overwrite:
        existing = list(output_dir.iterdir()) if output_dir.is_dir() else []
        if existing:
            print(
                f"Błąd: katalog wynikowy nie jest pusty: {output_dir}; "
                "użyj innego katalogu albo --allow-overwrite.",
                file=sys.stderr,
            )
            return 1

    train, test = train_test_split(
        used, test_size=args.test_size, random_state=args.seed, shuffle=True
    )
    if len(train) < 20 or len(test) < 5:
        print("Błąd: zbyt mały podział train/test", file=sys.stderr)
        return 1

    actual = test[TARGET].to_numpy(dtype=float)
    comparison_rows = []
    importance_rows: list[dict[str, object]] = []

    baseline = baseline_predictions(train, test)
    comparison_rows.append(
        {
            "method": "baseline",
            "importance_method": "",
            "n_train": len(train),
            "n_test": len(test),
            **compute_metrics(actual, baseline),
        }
    )

    print(f"Trening na {len(train)} wierszach, test {len(test)}; seed {args.seed}.")
    ridge_predictions, ridge_importance = fit_ridge(train, test, args.alpha)
    comparison_rows.append(
        {
            "method": "ridge",
            "importance_method": IMPORTANCE_METHODS["ridge"],
            "n_train": len(train),
            "n_test": len(test),
            **compute_metrics(actual, ridge_predictions),
        }
    )
    importance_rows.extend(feature_rows("ridge", ridge_importance))

    train_matrix, test_matrix = make_tree_matrix(train, test)
    rf_predictions, rf_importance = fit_random_forest(
        train_matrix,
        train[TARGET].to_numpy(dtype=float),
        test_matrix,
        trees=args.rf_trees,
        depth=args.rf_depth,
        seed=args.seed,
    )
    comparison_rows.append(
        {
            "method": "random_forest",
            "importance_method": IMPORTANCE_METHODS["random_forest"],
            "n_train": len(train),
            "n_test": len(test),
            **compute_metrics(actual, rf_predictions),
        }
    )
    importance_rows.extend(feature_rows("random_forest", rf_importance))

    hgb_predictions, hgb_importance = fit_hist_gradient_boosting(
        train_matrix,
        train[TARGET].to_numpy(dtype=float),
        test_matrix,
        actual,
        iterations=args.hgb_iterations,
        seed=args.seed,
        permutation_repeats=args.permutation_repeats,
        permutation_rows=args.permutation_rows,
    )
    comparison_rows.append(
        {
            "method": "hist_gradient_boosting",
            "importance_method": IMPORTANCE_METHODS["hist_gradient_boosting"],
            "n_train": len(train),
            "n_test": len(test),
            **compute_metrics(actual, hgb_predictions),
        }
    )
    importance_rows.extend(feature_rows("hist_gradient_boosting", hgb_importance))

    importance = importance_frame(importance_rows)
    comparison = pd.DataFrame(comparison_rows).sort_values("mae_pln").reset_index(drop=True)
    chart = make_chart(
        importance,
        data_version=data_version,
        n_train=len(train),
        n_test=len(test),
    )

    metadata = build_run_metadata(
        run_id=run_id,
        data_version=data_version,
        method="feature_importance",
        methods=["baseline", *METHODS],
        input_path=args.input,
        test_size=args.test_size,
        seed=args.seed,
        alpha=args.alpha,
        created_at=utc_now(),
    )
    metadata["outputs"] = {
        "feature_importance": "feature_importance.csv",
        "model_comparison": "model_comparison.csv",
        "chart": "feature_importance.png",
    }
    metadata["analysis"] = {
        "objective": "R4 feature importance",
        "target": TARGET,
        "features": RIDGE_FEATURES,
        "sample_limited": sample_limited,
        "scope_rows": len(used),
        "random_forest": {"trees": args.rf_trees, "max_depth": args.rf_depth},
        "hist_gradient_boosting": {
            "iterations": args.hgb_iterations,
            "learning_rate": 0.08,
            "max_leaf_nodes": 31,
        },
        "permutation": {
            "repeats": args.permutation_repeats,
            "rows": args.permutation_rows,
            "scoring": "neg_mean_absolute_error",
        },
    }

    files = {
        "feature_importance.csv": "\ufeff" + importance.round(4).to_csv(index=False),
        "model_comparison.csv": "\ufeff" + comparison.round(4).to_csv(index=False),
        "feature_importance.png": chart,
    }
    try:
        write_run(
            output_dir,
            run_metadata=metadata,
            files=files,
            allow_overwrite=args.allow_overwrite,
        )
    except FileExistsError as error:
        print(f"Błąd: {error}", file=sys.stderr)
        return 1

    print()
    print("Metryki na teście:")
    for _, row in comparison.iterrows():
        print(
            f"  {row['method']:<24} MAE {row['mae_pln']:>10.2f} PLN  "
            f"R2 {row['r2']:>7.4f}  MAPE {row['mape_pct']:>6.2f} %"
        )
    print()
    print("Ranking cech (top 5):")
    for method in METHODS:
        top = importance[importance["method"] == method].head(5)
        labels = ", ".join(
            f"{row.feature_label} {row.importance_pct:.1f}%"
            for row in top.itertuples(index=False)
        )
        print(f"  {method}: {labels}")
    print()
    print("Zapisano:")
    for name in files:
        print(f"  {output_dir / name}")
    print(f"  {output_dir / 'run.json'}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
