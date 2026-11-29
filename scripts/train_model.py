#!/usr/bin/env python3
"""Trenuje Ridge i kalibrator przedziału niepewności na pełnym zbiorze Używane.

Skrypt realizuje część R2: pipeline uczy się na train, kalibrator wyznacza
kwantyl reszt na osobnym zbiorze kalibracyjnym, a test służy wyłącznie do
raportowania metryk punktowych oraz empirycznego pokrycia przedziału.
Kalibracja nie widzi testu.

Zapis artefaktu jest atomowy: ``models/price-ridge.joblib`` i
``models/manifest.json`` powstają dopiero po poprawnym treningu i walidacji.
Manifest zawiera pola wymagane przez ``app/runtime.py`` oraz metadane
odtwarzalności (wersja danych, SHA256 wejścia, liczby wierszy, metryki).

Uruchomienie::

    python scripts/train_model.py data/processed/full-2026-11-01.csv \
        --data-version otomoto-2026-11-01 --model-version ridge-used-v1

Pełna walidacja schematu i zakresów danych treningowych należy do #7.
Ten skrypt sprawdza tylko warunki potrzebne do bezpiecznego treningu i
kalibracji.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.interval import LogResidualIntervalCalibrator
from app.modeling import (
    MODEL_FEATURES,
    NUMERIC_FEATURES,
    REQUIRED_COLUMNS,
    TARGET,
    build_pipeline,
    compute_metrics,
    point_predictions,
)

MIN_ROWS = 60
DEFAULT_COVERAGE = 0.9
MODEL_METHOD = "ridge_log_linear"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Trenuje Ridge i kalibrator przedziału na danych Używane."
    )
    parser.add_argument("input", type=Path, help="przetworzony CSV z kolumnami modelu")
    parser.add_argument(
        "--model-dir",
        type=Path,
        default=Path("models"),
        help="katalog na price-ridge.joblib i manifest.json (domyślnie models)",
    )
    parser.add_argument(
        "--data-version",
        required=True,
        help="identyfikator migawki, np. otomoto-2026-11-01",
    )
    parser.add_argument(
        "--model-version",
        default="ridge-used-v1",
        help="identyfikator wersji modelu (domyślnie ridge-used-v1)",
    )
    parser.add_argument(
        "--coverage",
        type=float,
        default=DEFAULT_COVERAGE,
        help="nominalne pokrycie przedziału w (0, 1), domyślnie 0.9",
    )
    parser.add_argument(
        "--test-size",
        type=float,
        default=0.15,
        help="udział zbioru testowego (domyślnie 0.15)",
    )
    parser.add_argument(
        "--calibration-size",
        type=float,
        default=0.15,
        help="udział zbioru kalibracyjnego (domyślnie 0.15)",
    )
    parser.add_argument("--seed", type=int, default=42, help="ziarno podziału (domyślnie 42)")
    parser.add_argument(
        "--alpha",
        type=float,
        default=1.0,
        help="kara L2 Ridge; wartość z kontraktu to 1.0",
    )
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=Path("results/model-evaluation"),
        help="katalog na podsumowanie metryk (domyślnie results/model-evaluation)",
    )
    return parser.parse_args()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def commit_timestamp() -> str:
    try:
        return subprocess.run(
            ["git", "log", "-1", "--format=%cI"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def snapshot_date(data_version: str) -> str | None:
    match = re.search(r"(\d{4}-\d{2}-\d{2})", data_version)
    return match.group(1) if match else None


def validate_training_frame(df: pd.DataFrame) -> None:
    missing_columns = [column for column in REQUIRED_COLUMNS if column not in df.columns]
    if missing_columns:
        raise ValueError(f"brak wymaganych kolumn: {', '.join(missing_columns)}")

    if "new_used" not in df.columns:
        raise ValueError("brak kolumny new_used; nie można wybrać zakresu Używane")

    missing_values = df[REQUIRED_COLUMNS].isna().sum()
    if int(missing_values.sum()) > 0:
        columns = ", ".join(missing_values[missing_values > 0].index)
        raise ValueError(f"braki wartości w kolumnach: {columns}")

    numeric = df[NUMERIC_FEATURES + [TARGET]].apply(pd.to_numeric, errors="coerce")
    if numeric.isna().any().any() or not np.isfinite(numeric.to_numpy(dtype=float)).all():
        raise ValueError("kolumny liczbowe muszą być skończone i mieć poprawne typy")

    if (numeric[TARGET] <= 0).any():
        raise ValueError("price_pln musi być dodatnie")


def split_frames(
    df: pd.DataFrame, test_size: float, calibration_size: float, seed: int
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    if not 0 < test_size < 1:
        raise ValueError("--test-size musi być w przedziale (0, 1)")
    if not 0 < calibration_size < 1:
        raise ValueError("--calibration-size musi być w przedziale (0, 1)")
    if test_size + calibration_size >= 1:
        raise ValueError("suma --test-size i --calibration-size musi być mniejsza od 1")

    train_and_calibration, test = train_test_split(
        df, test_size=test_size, random_state=seed, shuffle=True
    )
    calibration_fraction = calibration_size / (1 - test_size)
    train, calibration = train_test_split(
        train_and_calibration,
        test_size=calibration_fraction,
        random_state=seed,
        shuffle=True,
    )
    return train, calibration, test


def fit_and_evaluate(
    train: pd.DataFrame,
    calibration: pd.DataFrame,
    test: pd.DataFrame,
    *,
    alpha: float,
    coverage: float,
) -> tuple[object, LogResidualIntervalCalibrator, dict[str, float], dict[str, float]]:
    features = MODEL_FEATURES
    pipeline = build_pipeline(alpha=alpha, sparse_output=True, scale_numeric=True)
    pipeline.fit(train[features], np.log1p(train[TARGET].to_numpy(dtype=float)))

    calibration_log_prediction = pipeline.predict(calibration[features])
    calibration_residuals = (
        np.log1p(calibration[TARGET].to_numpy(dtype=float)) - calibration_log_prediction
    )
    calibrator = LogResidualIntervalCalibrator.from_residuals(
        calibration_residuals, coverage
    )

    point = point_predictions(pipeline, test)
    actual = test[TARGET].to_numpy(dtype=float)
    metrics = compute_metrics(actual, point)

    bounds = np.array(
        [calibrator.predict_interval(float(value)) for value in point], dtype=float
    )
    lower = bounds[:, 0]
    upper = bounds[:, 1]
    covered = (actual >= lower) & (actual <= upper)
    widths = upper - lower
    interval_metrics = {
        "empirical_coverage": float(np.mean(covered)),
        "mean_interval_width_pln": float(np.mean(widths)),
        "median_interval_width_pln": float(np.median(widths)),
        "min_lower_pln": float(np.min(lower)),
        "max_upper_pln": float(np.max(upper)),
    }

    if not np.isfinite(point).all() or (point <= 0).any():
        raise ValueError("model zwrócił niedodatnią lub nieskończoną prognozę")
    if not np.isfinite(bounds).all() or (lower <= 0).any():
        raise ValueError("kalibrator zwrócił niedodatnią lub nieskończoną granicę")
    if ((lower > point) | (point > upper)).any():
        raise ValueError("przedział nie zawiera prognozy punktowej")

    return pipeline, calibrator, metrics, interval_metrics


def atomic_json(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    os.replace(temporary, path)


def atomic_joblib(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    joblib.dump(payload, temporary)
    os.replace(temporary, path)


def write_evaluation(
    results_dir: Path,
    *,
    data_version: str,
    model_version: str,
    interval_method: str,
    coverage: float,
    n_train: int,
    n_calibration: int,
    n_test: int,
    metrics: dict[str, float],
    interval_metrics: dict[str, float],
    created_at: str,
) -> Path:
    path = results_dir / data_version / f"{model_version}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {
        "data_version": data_version,
        "model_version": model_version,
        "method": MODEL_METHOD,
        "interval_method": interval_method,
        "interval_coverage": coverage,
        "n_train": n_train,
        "n_calibration": n_calibration,
        "n_test": n_test,
        **metrics,
        **interval_metrics,
        "generated_at": created_at,
    }
    pd.DataFrame([row]).to_csv(path, index=False, encoding="utf-8-sig")
    return path


def main() -> int:
    args = parse_args()

    if not args.input.is_file():
        print(f"Błąd: nie znaleziono pliku wejściowego: {args.input}", file=sys.stderr)
        return 1
    if not 0 < args.coverage < 1:
        print("Błąd: --coverage musi być w przedziale (0, 1)", file=sys.stderr)
        return 1

    try:
        df = pd.read_csv(args.input, encoding="utf-8-sig", low_memory=False)
        validate_training_frame(df)
    except Exception as error:
        print(f"Błąd: {error}", file=sys.stderr)
        return 1

    total_rows = len(df)
    total_columns = len(df.columns)
    used = df[df["new_used"].astype(str).str.strip() == "Używane"].copy()
    excluded = total_rows - len(used)
    if len(used) < MIN_ROWS:
        print(
            f"Błąd: za mało rekordów Używane: {len(used)}, wymagane co najmniej {MIN_ROWS}",
            file=sys.stderr,
        )
        return 1
    if excluded:
        print(f"Uwaga: pominięto {excluded} rekordów poza zakresem Używane.")

    try:
        train, calibration, test = split_frames(
            used, args.test_size, args.calibration_size, args.seed
        )
        pipeline, calibrator, metrics, interval_metrics = fit_and_evaluate(
            train, calibration, test, alpha=args.alpha, coverage=args.coverage
        )
    except Exception as error:
        print(f"Błąd: trening lub kalibracja nie powiodły się: {error}", file=sys.stderr)
        return 1

    created_at = utc_now()
    manifest = {
        "schema_version": "1.0",
        "model_version": args.model_version,
        "data_version": args.data_version,
        "method": MODEL_METHOD,
        "target_transform": "log1p",
        "features": MODEL_FEATURES,
        "scope": "Używane",
        "interval_method": calibrator.method,
        "interval_coverage": float(args.coverage),
        "trained_at": created_at,
        "training_rows": len(train),
        "calibration_rows": len(calibration),
        "test_rows": len(test),
        "input_sha256": sha256_file(args.input),
        "source_file": args.input.as_posix(),
        "snapshot_date": snapshot_date(args.data_version),
        "row_count": total_rows,
        "column_count": total_columns,
        "scope_rows": len(used),
        "excluded_rows": excluded,
        "code_commit": git_commit(),
        "data_commit_timestamp": commit_timestamp(),
        "alpha": float(args.alpha),
        "seed": int(args.seed),
        "test_size": float(args.test_size),
        "calibration_size": float(args.calibration_size),
        "residual_quantile_log1p": calibrator.residual_quantile,
        "metrics": metrics,
        "interval_metrics": interval_metrics,
    }

    model_path = args.model_dir / "price-ridge.joblib"
    manifest_path = args.model_dir / "manifest.json"
    try:
        atomic_joblib(
            model_path,
            {"pipeline": pipeline, "interval_calibrator": calibrator},
        )
        atomic_json(manifest_path, manifest)
        evaluation_path = write_evaluation(
            args.results_dir,
            data_version=args.data_version,
            model_version=args.model_version,
            interval_method=calibrator.method,
            coverage=args.coverage,
            n_train=len(train),
            n_calibration=len(calibration),
            n_test=len(test),
            metrics=metrics,
            interval_metrics=interval_metrics,
            created_at=created_at,
        )
    except Exception as error:
        print(f"Błąd: nie udało się zapisać artefaktu: {error}", file=sys.stderr)
        return 1

    print(f"Plik wejściowy:     {args.input}")
    print(f"Zakres:             Używane ({len(used)} z {total_rows} rekordów)")
    print(
        f"Podział:            train {len(train)}, kalibracja {len(calibration)}, "
        f"test {len(test)} (seed {args.seed})"
    )
    print(f"Model:              Ridge(alpha={args.alpha}) na log1p(price_pln), standaryzacja cech liczbowych")
    print(f"Kalibracja:         {calibrator.method}, pokrycie nominalne {args.coverage:.2f}")
    print()
    print("Metryki punktowe na teście:")
    print(f"  MAE  {metrics['mae_pln']:.2f} PLN")
    print(f"  RMSE {metrics['rmse_pln']:.2f} PLN")
    print(f"  R2   {metrics['r2']:.4f}")
    print(f"  MAPE {metrics['mape_pct']:.2f} %")
    print()
    print("Przedział na teście (kalibracja nie używa testu):")
    print(f"  pokrycie empiryczne: {interval_metrics['empirical_coverage']:.4f}")
    print(f"  średnia szerokość:   {interval_metrics['mean_interval_width_pln']:.2f} PLN")
    print(f"  mediana szerokości:  {interval_metrics['median_interval_width_pln']:.2f} PLN")
    print()
    print("Zapisano:")
    print(f"  {model_path}")
    print(f"  {manifest_path}")
    print(f"  {evaluation_path}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
