from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from app.run_metadata import infer_data_version

REPO_ROOT = Path(__file__).resolve().parents[1]
SAMPLE = REPO_ROOT / "data" / "processed" / "sample-clean.csv"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_compare(runs_root: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "compare_methods.py"),
            str(SAMPLE),
            "--runs-root",
            str(runs_root),
            "--data-version",
            "otomoto-2026-11-01-sample",
            "--test-size",
            "0.2",
            "--seed",
            "42",
            *extra,
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def find_runs(root: Path) -> list[Path]:
    return sorted(path for path in root.rglob("run.json") if path.is_file())


def test_infers_data_version_from_full_snapshot_name() -> None:
    assert infer_data_version(Path("data/full-2026-11-01.csv")) == "otomoto-2026-11-01"
    assert infer_data_version(Path("data/processed/sample-clean.csv")) == "sample-clean"


def test_new_runs_get_unique_directories_and_complete_run_json(tmp_path) -> None:
    runs_root = tmp_path / "runs"

    first = run_compare(runs_root)
    second = run_compare(runs_root)

    assert first.returncode == 0, first.stderr
    assert second.returncode == 0, second.stderr
    run_files = find_runs(runs_root)
    assert len(run_files) == 2
    assert run_files[0].parent != run_files[1].parent

    payload = json.loads(run_files[0].read_text(encoding="utf-8"))
    assert payload["schema_version"] == "1.0"
    assert payload["data_version"] == "otomoto-2026-11-01-sample"
    assert payload["method"] == "ridge"
    assert payload["methods"] == ["baseline", "ridge"]
    assert payload["input_path"] == "data/processed/sample-clean.csv"
    assert payload["input_sha256"] == sha256(SAMPLE)
    assert payload["test_size"] == 0.2
    assert payload["seed"] == 42
    assert payload["alpha"] == 1.0
    assert payload["status"] == "completed"
    assert payload["outputs"] == {
        "comparison": "comparison.csv",
        "observations": "observations.csv",
    }
    datetime.fromisoformat(payload["created_at"].replace("Z", "+00:00"))
    assert (run_files[0].parent / "comparison.csv").is_file()
    assert (run_files[0].parent / "observations.csv").is_file()

    first_hashes = {
        name: sha256(run_files[0].parent / name)
        for name in ("comparison.csv", "observations.csv", "run.json")
    }
    third = run_compare(runs_root)
    assert third.returncode == 0, third.stderr
    for name, digest in first_hashes.items():
        assert sha256(run_files[0].parent / name) == digest, name


def test_explicit_output_directory_is_not_overwritten_without_flag(tmp_path) -> None:
    output_dir = tmp_path / "legacy"
    first = run_compare(tmp_path / "unused", "--output-dir", str(output_dir))
    assert first.returncode == 0, first.stderr

    second = run_compare(tmp_path / "unused", "--output-dir", str(output_dir))
    assert second.returncode != 0
    assert "--allow-overwrite" in second.stderr

    third = run_compare(
        tmp_path / "unused",
        "--output-dir",
        str(output_dir),
        "--allow-overwrite",
    )
    assert third.returncode == 0, third.stderr
    assert (output_dir / "run.json").is_file()
