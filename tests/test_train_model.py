from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from app.runtime import MODEL_FEATURES, PredictionRuntime

REPO_ROOT = Path(__file__).resolve().parents[1]


def make_training_csv(path: Path, rows: int = 80) -> None:
    rng = np.random.default_rng(7)
    makes = ["Toyota", "Skoda", "Ford", "BMW"]
    models = ["Corolla", "Octavia", "Focus", "Seria 3"]
    frames = []
    for index in range(rows):
        make = makes[index % len(makes)]
        year = 2010 + index % 12
        mileage = 20_000 + (index * 7_000) % 250_000
        engine = 1_200 + (index % 6) * 300
        power = 90 + (index % 8) * 20
        price = 25_000 + (year - 2010) * 4_500 + rng.integers(-2_000, 2_000)
        frames.append(
            {
                "make": make,
                "model": models[index % len(models)],
                "year": year,
                "mileage_km": mileage,
                "engine_cc": engine,
                "engine_power_km": power,
                "fuel_type": ["Benzyna", "Diesel"][index % 2],
                "gearbox": ["Manualna", "Automatyczna"][index % 2],
                "transmission": ["Napęd na przednie koła", "4x4"][index % 2],
                "body_type": ["Hatchback", "Kombi", "Sedan"][index % 3],
                "new_used": "Używane",
                "region": ["Mazowieckie", "Śląskie", "Wielkopolskie"][index % 3],
                "price_pln": int(price),
            }
        )
    pd.DataFrame(frames).to_csv(path, index=False, encoding="utf-8-sig")


def test_trained_artifact_loads_in_runtime_and_exposes_interval(tmp_path) -> None:
    training_csv = tmp_path / "training.csv"
    model_dir = tmp_path / "models"
    results_dir = tmp_path / "results"
    make_training_csv(training_csv)

    result = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "train_model.py"),
            str(training_csv),
            "--model-dir",
            str(model_dir),
            "--results-dir",
            str(results_dir),
            "--data-version",
            "test-2026-11-01",
            "--model-version",
            "ridge-test-v1",
            "--coverage",
            "0.8",
            "--test-size",
            "0.2",
            "--calibration-size",
            "0.2",
            "--seed",
            "42",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )

    assert result.returncode == 0, result.stderr
    assert (model_dir / "price-ridge.joblib").is_file()
    manifest = json.loads((model_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["features"] == MODEL_FEATURES
    assert manifest["scope"] == "Używane"
    assert manifest["target_transform"] == "log1p"
    assert manifest["interval_coverage"] == 0.8
    assert manifest["interval_method"] == "split_conformal_log_residual"
    assert 0 < manifest["interval_metrics"]["empirical_coverage"] <= 1
    assert manifest["training_rows"] > 0
    assert manifest["calibration_rows"] > 0

    runtime = PredictionRuntime.from_files(model_dir)
    prediction = runtime.predict(
        {
            "make": "Toyota",
            "model": "Corolla",
            "year": 2018,
            "mileage_km": 90_000,
            "engine_cc": 1_600,
            "engine_power_km": 110,
            "fuel_type": "Benzyna",
            "gearbox": "Manualna",
            "transmission": "Napęd na przednie koła",
            "body_type": "Hatchback",
            "region": "Mazowieckie",
        }
    )

    assert prediction.lower_pln <= prediction.estimated_price_pln <= prediction.upper_pln
    assert prediction.lower_pln > 0
    assert prediction.model_version == "ridge-test-v1"
    assert prediction.data_version == "test-2026-11-01"


def test_training_refuses_missing_required_column(tmp_path) -> None:
    training_csv = tmp_path / "broken.csv"
    pd.DataFrame({"make": ["Toyota"], "price_pln": [50_000]}).to_csv(
        training_csv, index=False
    )
    model_dir = tmp_path / "models"

    result = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "train_model.py"),
            str(training_csv),
            "--model-dir",
            str(model_dir),
            "--data-version",
            "test-2026-11-01",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )

    assert result.returncode != 0
    assert "brak wymaganych kolumn" in result.stderr
    assert not (model_dir / "price-ridge.joblib").exists()
