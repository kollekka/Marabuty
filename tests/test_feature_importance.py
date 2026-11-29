from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


def make_csv(path: Path, rows: int = 200) -> None:
    rng = np.random.default_rng(3)
    makes = ["Toyota", "Skoda", "Ford", "BMW"]
    models = ["Corolla", "Octavia", "Focus", "Seria 3"]
    records = []
    for index in range(rows):
        year = 2008 + index % 17
        mileage = 10_000 + (index * 11_000) % 300_000
        power = 80 + (index % 10) * 25
        price = 18_000 + (year - 2008) * 5_000 + rng.integers(-3_000, 3_000)
        records.append(
            {
                "make": makes[index % 4],
                "model": models[index % 4],
                "year": year,
                "mileage_km": mileage,
                "engine_cc": 1_000 + (index % 8) * 250,
                "engine_power_km": power,
                "fuel_type": ["Benzyna", "Diesel"][index % 2],
                "gearbox": ["Manualna", "Automatyczna"][index % 2],
                "transmission": ["Napęd na przednie koła", "4x4"][index % 2],
                "body_type": ["Hatchback", "Kombi", "Sedan"][index % 3],
                "new_used": "Używane",
                "region": ["Mazowieckie", "Śląskie", "Wielkopolskie"][index % 3],
                "price_pln": int(max(price, 2_000)),
            }
        )
    pd.DataFrame(records).to_csv(path, index=False, encoding="utf-8-sig")


def test_feature_importance_writes_rankings_metrics_and_chart(tmp_path) -> None:
    input_path = tmp_path / "input.csv"
    output_dir = tmp_path / "feature-importance"
    make_csv(input_path)

    result = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "feature_importance.py"),
            str(input_path),
            "--output-dir",
            str(output_dir),
            "--data-version",
            "test-2026-11-01",
            "--run-id",
            "fi-test",
            "--test-size",
            "0.2",
            "--seed",
            "42",
            "--rf-trees",
            "10",
            "--rf-depth",
            "6",
            "--hgb-iterations",
            "15",
            "--permutation-repeats",
            "2",
            "--permutation-rows",
            "50",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )

    assert result.returncode == 0, result.stderr
    importance = pd.read_csv(output_dir / "feature_importance.csv", encoding="utf-8-sig")
    comparison = pd.read_csv(output_dir / "model_comparison.csv", encoding="utf-8-sig")
    metadata = json.loads((output_dir / "run.json").read_text(encoding="utf-8"))

    assert set(importance["method"]) == {
        "ridge",
        "random_forest",
        "hist_gradient_boosting",
    }
    assert len(importance) == 3 * 12
    for _, group in importance.groupby("method"):
        assert sorted(group["rank"].tolist()) == list(range(1, 13))
        assert group["importance_pct"].sum() == pytest.approx(100.0, abs=1e-3)
    assert set(comparison["method"]) == {
        "baseline",
        "ridge",
        "random_forest",
        "hist_gradient_boosting",
    }
    assert (output_dir / "feature_importance.png").read_bytes().startswith(b"\x89PNG")
    assert metadata["outputs"]["chart"] == "feature_importance.png"
    assert metadata["analysis"]["sample_limited"] is True
