#!/usr/bin/env python3
"""Trening artefaktu modelu produkcyjnego dla ``POST /predict``.

Skrypt czyta przetworzony CSV, ogranicza dane do ``new_used = Używane``,
trenuje LightGBM na ``log1p(price_pln)``, kalibruje przedział metodą
split conformal w pasmach ceny i zapisuje:

- ``models/price-lightgbm.joblib`` - model, kategorie i kalibrator,
- ``models/manifest.json`` - metadane wymagane przez runtime,
- ``results/production/training-metrics.json`` - metryki i liczebności.

Uruchomienie::

    python scripts/train_model.py data/processed/full-2026-11-01.csv \
        --output-dir models --coverage 0.8

Skrypt nie nadpisuje istniejącego artefaktu bez ``--force``. Brak kolumn,
brak danych lub błąd zapisu kończy się kodem różnym od zera.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

# Uruchomienie ``python scripts/train_model.py`` ma widzieć ``app`` i ``src``.
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import joblib  # noqa: E402

from app.features import CATEGORICAL_FEATURES, MODEL_FEATURES, NUMERIC_FEATURES  # noqa: E402
from scripts.validate_training_data import validate_training_data  # noqa: E402
from src.data_loader import DataValidationError, load_dataset  # noqa: E402
from src.production_model import bundle_for_joblib, train_bundle  # noqa: E402

MODEL_FILENAME = "price-lightgbm.joblib"
MANIFEST_FILENAME = "manifest.json"
MODEL_METHOD = "lightgbm_log_target"
INTERVAL_METHOD = "split_conformal_mondrian_log_price_band"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Trenuje LightGBM i zapisuje artefakt oraz manifest dla API."
    )
    parser.add_argument("input", type=Path, help="przetworzony plik CSV (po prepare_data.py)")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("models"),
        help="katalog na price-lightgbm.joblib i manifest.json (domyślnie models)",
    )
    parser.add_argument(
        "--coverage",
        type=float,
        default=0.8,
        help="nominalne pokrycie przedziału, w przedziale (0,1) (domyślnie 0.8)",
    )
    parser.add_argument("--seed", type=int, default=42, help="ziarno podziału (domyślnie 42)")
    parser.add_argument(
        "--calibration-size",
        type=float,
        default=0.15,
        help="udział zbioru kalibracyjnego (domyślnie 0.15)",
    )
    parser.add_argument(
        "--test-size",
        type=float,
        default=0.15,
        help="udział zbioru testowego (domyślnie 0.15)",
    )
    parser.add_argument(
        "--model-version",
        default="lgbm-used-v1",
        help="identyfikator wersji modelu w manifeście",
    )
    parser.add_argument(
        "--data-version",
        default="otomoto-2026-11-01",
        help="identyfikator wersji danych w manifeście",
    )
    parser.add_argument(
        "--metrics-output",
        type=Path,
        default=Path("results/production/training-metrics.json"),
        help="plik z metrykami treningu",
    )
    parser.add_argument(
        "--min-created-at",
        default=None,
        help="opcjonalna dolna granica okna migawki dla created_at",
    )
    parser.add_argument(
        "--max-created-at",
        default=None,
        help="opcjonalna górna granica okna migawki dla created_at",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="pozwala nadpisać istniejący artefakt i plik metryk",
    )
    return parser.parse_args()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def json_safe(value):
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [json_safe(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def refuse_overwrite(paths: list[Path], force: bool) -> None:
    existing = [path for path in paths if path.exists()]
    if existing and not force:
        joined = ", ".join(str(path) for path in existing)
        raise FileExistsError(
            f"Plik wynikowy już istnieje: {joined}; użyj --force, aby nadpisać"
        )


def main() -> int:
    args = parse_args()
    model_path = args.output_dir / MODEL_FILENAME
    manifest_path = args.output_dir / MANIFEST_FILENAME
    metrics_path = args.metrics_output

    try:
        refuse_overwrite([model_path, manifest_path, metrics_path], args.force)
    except FileExistsError as error:
        print(f"Błąd: {error}", file=sys.stderr)
        return 1

    try:
        dataset = load_dataset(
            args.input,
            min_created_at=args.min_created_at,
            max_created_at=args.max_created_at,
        )
        used = dataset[
            dataset["new_used"].astype("string").str.strip().eq("Używane")
        ].reset_index(drop=True)
        if len(used) < 20:
            raise DataValidationError(
                f"Po filtrze Używane zostało {len(used)} rekordów; wymagane co najmniej 20"
            )
        used["gearbox"] = used["gearbox"].fillna("Nieznana")

        # Walidator danych treningowych działa na dokładnie tych kolumnach,
        # których wymaga model. Jego błąd zatrzymuje trening przed zapisem artefaktu.
        training_columns = [
            column
            for column in ["created_at", "new_used", *MODEL_FEATURES, "price_pln"]
            if column in used.columns
        ]
        validate_training_data(
            used[training_columns],
            allow_extra_columns=False,
            require_chronology=bool(args.min_created_at or args.max_created_at),
        )

        print(f"Plik wejściowy: {args.input}")
        print(f"Rekordy po filtrze Używane: {len(used)}")
        print(
            f"Podział: test={args.test_size}, kalibracja={args.calibration_size}, "
            f"seed={args.seed}, coverage={args.coverage}"
        )

        result = train_bundle(
            used,
            coverage=args.coverage,
            seed=args.seed,
            calibration_size=args.calibration_size,
            test_size=args.test_size,
        )
    except (DataValidationError, ValueError) as error:
        print(f"Błąd: {error}", file=sys.stderr)
        return 1

    metrics = {
        "model_version": args.model_version,
        "data_version": args.data_version,
        "method": MODEL_METHOD,
        "interval_method": INTERVAL_METHOD,
        "interval_coverage_nominal": args.coverage,
        "seed": args.seed,
        "source_file": str(args.input),
        "input_sha256": sha256_file(args.input),
        "rows_after_scope_filter": len(used),
        "n_train": result.n_train,
        "n_calibration": result.n_calibration,
        "n_test": result.n_test,
        "best_iteration": result.best_iteration,
        "test": result.metrics,
    }

    manifest = {
        "model_version": args.model_version,
        "data_version": args.data_version,
        "method": MODEL_METHOD,
        "target_transform": "log1p",
        "features": list(MODEL_FEATURES),
        "scope": "Używane",
        "interval_method": INTERVAL_METHOD,
        "interval_coverage": args.coverage,
        "trained_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "training_rows": result.n_train,
        "calibration_rows": result.n_calibration,
        "test_rows": result.n_test,
        "best_iteration": result.best_iteration,
        "seed": args.seed,
        "numeric_features": list(NUMERIC_FEATURES),
        "categorical_features": list(CATEGORICAL_FEATURES),
        "source_file": str(args.input),
        "input_sha256": metrics["input_sha256"],
        "snapshot_date": "2026-11-01",
        "row_count": len(used),
        "column_count": int(dataset.shape[1]),
        "metrics": result.metrics,
    }

    try:
        args.output_dir.mkdir(parents=True, exist_ok=True)
        metrics_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(bundle_for_joblib(result), model_path, compress=3)
        manifest_path.write_text(
            json.dumps(json_safe(manifest), ensure_ascii=False, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        metrics_path.write_text(
            json.dumps(json_safe(metrics), ensure_ascii=False, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
    except Exception as error:
        print(f"Błąd zapisu artefaktu: {error}", file=sys.stderr)
        return 1

    test = result.metrics
    print("Metryki na teście:")
    print(f"  MAE  {test['mae_pln']:.2f} PLN")
    print(f"  RMSE {test['rmse_pln']:.2f} PLN")
    print(f"  R2   {test['r2']:.4f}")
    print(f"  MAPE {test['mape_pct']:.2f} %")
    print(
        "  pokrycie przedziału "
        f"{test['interval_coverage_empirical']:.3f} (nominalne {args.coverage:.3f})"
    )
    print(f"Zapisano: {model_path}")
    print(f"Zapisano: {manifest_path}")
    print(f"Zapisano: {metrics_path}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
