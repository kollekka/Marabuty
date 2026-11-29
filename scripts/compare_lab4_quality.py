#!/usr/bin/env python3
"""Porównanie jakości metody z Lab 4 na tej samej próbce i podziale.

Skrypt odtwarza kontrakt Lab 4 (``docs/experiment.md``):

- próbka ``data/processed/sample-clean.csv`` (25 rekordów),
- podziały 80/20 i 70/30 z ziarnem 42,
- ``Ridge(alpha=1.0)`` na ``log1p(price_pln)``,
- metryki MAE, RMSE, R² i MAPE na teście.

Dla każdego przypadku testowego wywołuje rzeczywisty interfejs projektu
``src.method.forecast(history, vehicle)``. Historia to wyłącznie wiersze
treningowe z tego samego podziału: bieżący wiersz i pozostałe wiersze testowe
nie wchodzą do uczenia, a ``price_pln`` nie jest przekazywana jako cecha.
Wynik jednostkowy trafia do ``results/lab7/analytical-observations.csv``,
a podsumowanie kontroli do ``results/lab7/quality-summary.json``.

Dopasowanie odbywa się po ``id``, dacie ``created_at`` i ``row_index``, nie
po pozycji wiersza w pliku. Skrypt przerywa pracę kodem 1, jeśli brakuje
przypadku, powtarza się klucz albo różnica metryki przekracza tolerancję.

Uruchomienie::

    python scripts/compare_lab4_quality.py

Próba 70/30 z Lab 4 ma 17 wierszy historii, czyli mniej niż domyślne
``MIN_HISTORY_ROWS=20`` w ``src/method.py``. Skrypt jawnie obniża ten próg
tylko dla tej próby i zapisuje informację o tym w podsumowaniu.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.modeling import MODEL_FEATURES, TARGET, compute_metrics
from src.method import MIN_HISTORY_ROWS, forecast

DATA_VERSION = "otomoto-2026-11-01-sample"
DEFAULT_INPUT = PROJECT_ROOT / "data" / "processed" / "sample-clean.csv"
DEFAULT_LAB4_ROOT = PROJECT_ROOT / "results" / "lab4"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "results" / "lab7"
SPLIT_LABELS = {0.2: "80_20", 0.3: "70_30"}
LAB4_SUBDIRS = {0.2: Path("."), 0.3: Path("sensitivity")}
TOLERANCE_PLN = 0.01
TOLERANCE_R2 = 0.0001
TOLERANCE_MAPE_PCT = 0.01

CSV_COLUMNS = [
    "split",
    "test_size",
    "seed",
    "alpha",
    "evaluation_date",
    "row_index",
    "id",
    "make",
    "model",
    "year",
    "mileage_km",
    "actual_price_pln",
    "forecast_pln",
    "abs_error_pln",
    "ape_pct",
    "lab4_model_pred_pln",
    "difference_vs_lab4_pln",
    "history_rows",
    "match_status",
]

OBSERVATION_COLUMNS = [
    "split",
    "row_index",
    "id",
    "make",
    "model",
    "year",
    "mileage_km",
    "price_pln",
    "model_pred_pln",
    "model_abs_error_pln",
    "model_ape_pct",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Porównuje metodę Lab 7 z zapisanymi wynikami Lab 4."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT,
        help="próbka CSV użyta w Lab 4 (domyślnie data/processed/sample-clean.csv)",
    )
    parser.add_argument(
        "--lab4-dir",
        type=Path,
        default=DEFAULT_LAB4_ROOT,
        help="katalog historycznych wyników Lab 4 (domyślnie results/lab4)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="katalog wyników Lab 7 (domyślnie results/lab7)",
    )
    parser.add_argument(
        "--splits",
        type=float,
        nargs="+",
        default=[0.2, 0.3],
        help="udziały testu do porównania (domyślnie 0.2 0.3, jak w Lab 4)",
    )
    parser.add_argument("--seed", type=int, default=42, help="ziarno podziału (42)")
    parser.add_argument("--alpha", type=float, default=1.0, help="kara Ridge (1.0)")
    parser.add_argument(
        "--tolerance-pln",
        type=float,
        default=TOLERANCE_PLN,
        help="maksymalna różnica prognozy i metryk w PLN (0.01)",
    )
    return parser.parse_args()


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_csv(path: Path) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(f"Nie znaleziono pliku: {path}")
    return pd.read_csv(path, encoding="utf-8-sig")


def validate_sample(sample: pd.DataFrame) -> None:
    missing = [column for column in ["id", "created_at", TARGET, *MODEL_FEATURES] if column not in sample.columns]
    if missing:
        raise ValueError(f"Brak wymaganych kolumn w próbce: {', '.join(missing)}")
    if sample.empty:
        raise ValueError("Próbka jest pusta")
    duplicate_ids = int(sample["id"].duplicated().sum())
    if duplicate_ids:
        raise ValueError(f"Próbka zawiera {duplicate_ids} zduplikowanych id")
    missing_values = int(sample[["id", "created_at", TARGET, *MODEL_FEATURES]].isna().sum().sum())
    if missing_values:
        raise ValueError(f"Próbka zawiera {missing_values} braków w wymaganych kolumnach")
    if (sample[TARGET] <= 0).any():
        raise ValueError("Próbka zawiera ceny niedodatnie")
    try:
        dates = pd.to_datetime(sample["created_at"], utc=True)
    except (TypeError, ValueError) as error:
        raise ValueError(f"Niepoprawna kolumna created_at: {error}") from error
    if dates.isna().any():
        raise ValueError("Kolumna created_at zawiera braki lub niepoprawne daty")


def split_label(test_size: float) -> str:
    train_share = int(round((1 - test_size) * 100))
    test_share = int(round(test_size * 100))
    return f"{train_share}_{test_share}"


def lab4_paths(root: Path, test_size: float) -> tuple[Path, Path]:
    directory = root / LAB4_SUBDIRS.get(test_size, Path(f"test-size-{test_size}"))
    return directory / "observations.csv", directory / "comparison.csv"


def validate_lab4_observations(
    observations: pd.DataFrame,
    *,
    split: str,
) -> None:
    missing = [column for column in OBSERVATION_COLUMNS if column not in observations.columns]
    if missing:
        raise ValueError(
            f"Brak wymaganych kolumn w observations.csv dla {split}: {', '.join(missing)}"
        )
    if observations.empty:
        raise ValueError(f"Brak obserwacji Lab 4 dla podziału {split}")
    duplicate_ids = int(observations["id"].duplicated().sum())
    if duplicate_ids:
        raise ValueError(
            f"Lab 4 dla {split} zawiera {duplicate_ids} zduplikowanych id"
        )
    if observations.isna().any().any():
        raise ValueError(f"Lab 4 dla {split} zawiera braki wartości")
    if not (observations["split"] == split).all():
        raise ValueError(f"Plik Lab 4 nie opisuje wyłącznie podziału {split}")


def attach_dates(observations: pd.DataFrame, sample: pd.DataFrame) -> pd.DataFrame:
    dates = sample.loc[:, ["id", "created_at"]].copy()
    dates["evaluation_date"] = pd.to_datetime(
        dates["created_at"], utc=True
    ).dt.strftime("%Y-%m-%d")
    merged = observations.merge(
        dates.loc[:, ["id", "evaluation_date"]],
        on="id",
        how="left",
        validate="one_to_one",
    )
    if merged["evaluation_date"].isna().any():
        missing_ids = ", ".join(merged.loc[merged["evaluation_date"].isna(), "id"].astype(str))
        raise ValueError(f"Nie dopasowano daty dla id: {missing_ids}")
    return merged


def recreate_split(
    sample: pd.DataFrame, test_size: float, seed: int
) -> tuple[pd.DataFrame, pd.DataFrame]:
    train, test = train_test_split(
        sample,
        test_size=test_size,
        random_state=seed,
        shuffle=True,
    )
    return train, test


def compare_split(
    sample: pd.DataFrame,
    *,
    test_size: float,
    seed: int,
    alpha: float,
    lab4_root: Path,
    tolerance_pln: float,
) -> tuple[list[dict[str, object]], dict[str, object]]:
    split = SPLIT_LABELS.get(test_size, split_label(test_size))
    observations_path, comparison_path = lab4_paths(lab4_root, test_size)
    lab4_observations = read_csv(observations_path)
    lab4_comparison = read_csv(comparison_path)
    validate_lab4_observations(lab4_observations, split=split)

    train, test = recreate_split(sample, test_size, seed)
    if len(train) < 1 or len(test) < 1:
        raise ValueError(f"Podział {split} jest pusty")

    min_rows = min(MIN_HISTORY_ROWS, len(train))
    guard_overridden = min_rows < MIN_HISTORY_ROWS
    if guard_overridden:
        print(
            f"Uwaga: {split} ma {len(train)} wierszy historii; "
            f"obniżam min_rows z {MIN_HISTORY_ROWS} do {min_rows}."
        )

    lab4_by_id = lab4_observations.set_index("id", drop=False)
    test_by_id = test.set_index("id", drop=False)
    if set(lab4_by_id.index) != set(test_by_id.index):
        missing = sorted(set(lab4_by_id.index) - set(test_by_id.index))
        extra = sorted(set(test_by_id.index) - set(lab4_by_id.index))
        raise ValueError(
            f"Zbiór testowy {split} nie zgadza się z Lab 4; "
            f"brakuje: {missing}, nadmiarowe: {extra}"
        )

    rows: list[dict[str, object]] = []
    for row_index, vehicle_row in test.sort_index().iterrows():
        vehicle_id = vehicle_row["id"]
        reference = lab4_by_id.loc[vehicle_id]
        if int(reference["row_index"]) != int(row_index):
            raise ValueError(
                f"id {vehicle_id}: row_index {row_index} nie zgadza się z Lab 4 "
                f"({int(reference['row_index'])})"
            )
        if vehicle_id in set(train["id"]):
            raise ValueError(f"id {vehicle_id} wycieka do historii")
        if set(test["id"]) & set(train["id"]):
            raise ValueError("Zbiory train i test nie są rozłączne")

        vehicle = vehicle_row[MODEL_FEATURES].to_dict()
        prediction = forecast(
            train,
            vehicle,
            alpha=alpha,
            min_rows=min_rows,
        )
        actual = float(vehicle_row[TARGET])
        lab4_prediction = float(reference["model_pred_pln"])
        abs_error = abs(actual - prediction)
        difference = prediction - lab4_prediction

        rows.append(
            {
                "split": split,
                "test_size": test_size,
                "seed": seed,
                "alpha": alpha,
                "evaluation_date": str(
                    pd.to_datetime(vehicle_row["created_at"], utc=True).date()
                ),
                "row_index": int(row_index),
                "id": vehicle_id,
                "make": vehicle_row["make"],
                "model": vehicle_row["model"],
                "year": int(vehicle_row["year"]),
                "mileage_km": int(vehicle_row["mileage_km"]),
                "actual_price_pln": actual,
                "forecast_pln": prediction,
                "abs_error_pln": abs_error,
                "ape_pct": abs_error / actual * 100,
                "lab4_model_pred_pln": lab4_prediction,
                "difference_vs_lab4_pln": difference,
                "history_rows": len(train),
                "match_status": "matched",
            }
        )

    result = pd.DataFrame(rows, columns=CSV_COLUMNS).sort_values("row_index").reset_index(drop=True)
    if len(result) != len(lab4_observations):
        raise ValueError(
            f"Liczba wyników {split} ({len(result)}) różni się od Lab 4 "
            f"({len(lab4_observations)})"
        )
    if result.isna().any().any():
        raise ValueError(f"Wynik {split} zawiera braki wartości")
    duplicate_keys = int(result.duplicated(subset=["split", "evaluation_date", "id"]).sum())
    if duplicate_keys:
        raise ValueError(f"Wynik {split} zawiera {duplicate_keys} zduplikowanych kluczy")
    if not (result["forecast_pln"] > 0).all():
        raise ValueError(f"Wynik {split} zawiera prognozę niedodatnią")

    metrics = compute_metrics(
        result["actual_price_pln"].to_numpy(dtype=float),
        result["forecast_pln"].to_numpy(dtype=float),
    )
    lab4_ridge = lab4_comparison.loc[lab4_comparison["method"] == "ridge"]
    if len(lab4_ridge) != 1:
        raise ValueError(f"Brak dokładnie jednego wiersza ridge w {comparison_path}")
    lab4_row = lab4_ridge.iloc[0]
    lab4_metrics = {
        "mae_pln": float(lab4_row["mae_pln"]),
        "rmse_pln": float(lab4_row["rmse_pln"]),
        "r2": float(lab4_row["r2"]),
        "mape_pct": float(lab4_row["mape_pct"]),
    }

    differences = {
        "mae_pln": metrics["mae_pln"] - lab4_metrics["mae_pln"],
        "rmse_pln": metrics["rmse_pln"] - lab4_metrics["rmse_pln"],
        "r2": metrics["r2"] - lab4_metrics["r2"],
        "mape_pct": metrics["mape_pct"] - lab4_metrics["mape_pct"],
    }
    tolerances = {
        "mae_pln": tolerance_pln,
        "rmse_pln": tolerance_pln,
        "r2": TOLERANCE_R2,
        "mape_pct": TOLERANCE_MAPE_PCT,
    }
    within_tolerance = all(
        abs(differences[key]) <= tolerances[key] for key in differences
    )
    max_forecast_difference = float(result["difference_vs_lab4_pln"].abs().max())
    if max_forecast_difference > tolerance_pln:
        within_tolerance = False

    summary: dict[str, object] = {
        "split": split,
        "test_size": test_size,
        "seed": seed,
        "alpha": alpha,
        "n_train": len(train),
        "n_test": len(test),
        "min_history_rows": min_rows,
        "history_guard_overridden": guard_overridden,
        "metrics": {key: round(value, 6) for key, value in metrics.items()},
        "lab4_metrics": lab4_metrics,
        "differences": {key: round(value, 6) for key, value in differences.items()},
        "tolerances": tolerances,
        "max_forecast_difference_pln": round(max_forecast_difference, 6),
        "within_tolerance": within_tolerance,
    }
    if not within_tolerance:
        raise ValueError(
            f"Różnica względem Lab 4 dla {split} przekracza tolerancję: {summary}"
        )
    return rows, summary


def main() -> int:
    args = parse_args()
    try:
        sample = read_csv(args.input)
        validate_sample(sample)
        if not args.splits:
            raise ValueError("Podaj co najmniej jeden udział testu")
        if any(not 0 < test_size < 1 for test_size in args.splits):
            raise ValueError("--splits musi zawierać wartości z przedziału (0, 1)")

        all_rows: list[dict[str, object]] = []
        split_summaries: list[dict[str, object]] = []
        for test_size in args.splits:
            print(
                f"Porównanie podziału {SPLIT_LABELS.get(test_size, split_label(test_size))}: "
                f"test_size={test_size}, seed={args.seed}, alpha={args.alpha}"
            )
            rows, summary = compare_split(
                sample,
                test_size=test_size,
                seed=args.seed,
                alpha=args.alpha,
                lab4_root=args.lab4_dir,
                tolerance_pln=args.tolerance_pln,
            )
            all_rows.extend(rows)
            split_summaries.append(summary)
            print(
                "  MAE {:.2f} PLN (Lab 4: {:.2f}, różnica {:+.6f}), "
                "maks. różnica prognozy {:.4f} PLN".format(
                    summary["metrics"]["mae_pln"],
                    summary["lab4_metrics"]["mae_pln"],
                    summary["differences"]["mae_pln"],
                    summary["max_forecast_difference_pln"],
                )
            )

        result = pd.DataFrame(all_rows, columns=CSV_COLUMNS)
        try:
            input_path = args.input.resolve().relative_to(PROJECT_ROOT).as_posix()
        except ValueError:
            input_path = args.input.as_posix()
        duplicate_keys = int(
            result.duplicated(subset=["split", "evaluation_date", "id"]).sum()
        )
        if duplicate_keys:
            raise ValueError(f"Wynik zawiera {duplicate_keys} zduplikowanych kluczy")
        if result.isna().any().any():
            raise ValueError("Wynik zawiera braki wartości")
        if not all(summary["within_tolerance"] for summary in split_summaries):
            raise ValueError("Co najmniej jeden podział przekracza tolerancję Lab 4")

        output_dir = args.output_dir
        output_dir.mkdir(parents=True, exist_ok=True)
        observations_path = output_dir / "analytical-observations.csv"
        summary_path = output_dir / "quality-summary.json"

        result.to_csv(observations_path, index=False, encoding="utf-8-sig")
        summary = {
            "schema_version": "1.0",
            "generated_at": utc_now(),
            "data_version": DATA_VERSION,
            "input_path": input_path,
            "input_sha256": file_sha256(args.input),
            "interface": "src.method.forecast",
            "method": "ridge_log_linear",
            "parameters": {"alpha": args.alpha, "seed": args.seed},
            "match_keys": ["split", "evaluation_date", "id", "row_index"],
            "checks": {
                "input_rows": int(len(sample)),
                "input_duplicate_ids": int(sample["id"].duplicated().sum()),
                "output_rows": int(len(result)),
                "output_duplicate_keys": duplicate_keys,
                "missing_values": int(result.isna().sum().sum()),
                "all_splits_within_tolerance": True,
            },
            "splits": split_summaries,
        }
        summary_path.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

        print(f"Zapisano: {observations_path} ({len(result)} wierszy)")
        print(f"Zapisano: {summary_path}")
        return 0
    except (OSError, ValueError) as error:
        print(f"Błąd: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
