from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pandas as pd

from app.validation import (
    validate_manifest_file,
    validate_processed_file,
    validate_results_directory,
    validate_run_directory,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_current_manifest_results_and_processed_file_pass() -> None:
    assert validate_manifest_file(REPO_ROOT / "models" / "manifest.json").ok
    assert validate_run_directory(REPO_ROOT / "results" / "lab4").ok
    assert validate_results_directory(REPO_ROOT / "results" / "lab4").ok
    assert validate_processed_file(
        REPO_ROOT / "data" / "processed" / "sample-clean.csv"
    ).ok


def test_manifest_validation_rejects_wrong_feature_order_and_coverage(tmp_path) -> None:
    manifest = json.loads(
        (REPO_ROOT / "models" / "manifest.json").read_text(encoding="utf-8")
    )
    manifest["features"] = list(reversed(manifest["features"]))
    manifest["interval_coverage"] = 1.0
    bad_path = tmp_path / "manifest.json"
    bad_path.write_text(json.dumps(manifest), encoding="utf-8")

    report = validate_manifest_file(bad_path)

    assert not report.ok
    failed_names = [name for name, ok, _ in report.checks if not ok]
    assert "features" in failed_names
    assert "interval_coverage" in failed_names


def test_manifest_validation_rejects_missing_required_field(tmp_path) -> None:
    manifest = json.loads(
        (REPO_ROOT / "models" / "manifest.json").read_text(encoding="utf-8")
    )
    manifest.pop("scope")
    bad_path = tmp_path / "manifest.json"
    bad_path.write_text(json.dumps(manifest), encoding="utf-8")

    report = validate_manifest_file(bad_path)

    assert not report.ok
    assert any("Wymagane pola" == name and not ok for name, ok, _ in report.checks)


def test_results_validation_rejects_duplicate_key_and_non_finite_values(tmp_path) -> None:
    for name in ("comparison.csv", "observations.csv"):
        source = REPO_ROOT / "results" / "lab4" / name
        (tmp_path / name).write_bytes(source.read_bytes())

    observations = pd.read_csv(tmp_path / "observations.csv", encoding="utf-8-sig")
    observations.loc[0, "model_pred_pln"] = float("inf")
    observations = pd.concat([observations, observations.iloc[[0]]], ignore_index=True)
    observations.to_csv(tmp_path / "observations.csv", index=False, encoding="utf-8-sig")

    report = validate_results_directory(tmp_path)

    assert not report.ok
    failed_names = [name for name, ok, _ in report.checks if not ok]
    assert "observations: typy i skończoność" in failed_names
    assert "Unikalność (split, row_index)" in failed_names


def test_processed_validation_rejects_bad_flag_and_duplicate_id(tmp_path) -> None:
    frame = pd.read_csv(
        REPO_ROOT / "data" / "processed" / "sample-clean.csv",
        encoding="utf-8-sig",
        low_memory=False,
    )
    frame.loc[1, "id"] = frame.loc[0, "id"]
    frame.loc[0, "has_ac"] = 2
    bad_path = tmp_path / "sample-clean.csv"
    frame.to_csv(bad_path, index=False, encoding="utf-8-sig")

    report = validate_processed_file(bad_path)

    assert not report.ok
    failed_names = [name for name, ok, _ in report.checks if not ok]
    assert "Unikalność id" in failed_names
    assert "Flagi 0/1" in failed_names


def test_cli_bad_csv_returns_nonzero_and_prints_fail(tmp_path) -> None:
    for name in ("comparison.csv", "observations.csv"):
        source = REPO_ROOT / "results" / "lab4" / name
        (tmp_path / name).write_bytes(source.read_bytes())
    observations = pd.read_csv(tmp_path / "observations.csv", encoding="utf-8-sig")
    observations.loc[0, "price_pln"] = -1
    observations.to_csv(tmp_path / "observations.csv", index=False, encoding="utf-8-sig")

    result = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "validate_files.py"),
            "--results",
            str(tmp_path),
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )

    assert result.returncode != 0
    assert "FAIL  Znaki i jednostki observations.csv" in result.stdout
    assert "Wynik końcowy: FAIL" in result.stdout


def test_cli_bad_manifest_returns_nonzero_and_prints_fail(tmp_path) -> None:
    manifest = json.loads(
        (REPO_ROOT / "models" / "manifest.json").read_text(encoding="utf-8")
    )
    manifest["target_transform"] = "raw"
    bad_path = tmp_path / "bad-manifest.json"
    bad_path.write_text(json.dumps(manifest), encoding="utf-8")

    result = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "validate_files.py"),
            "--manifest",
            str(bad_path),
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )

    assert result.returncode != 0
    assert "FAIL  target_transform" in result.stdout
    assert "Wynik końcowy: FAIL" in result.stdout
