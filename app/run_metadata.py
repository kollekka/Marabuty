"""Wersjonowanie uruchomień analiz i atomowy zapis wyników.

Każdy nowy run trafia do ``results/runs/<data_version>/<run_id>/`` i zawiera
``run.json`` oraz pliki wynikowe. ``run_id`` łączy czas UTC z losowym
sufiksem, a zapis plików odbywa się przez plik tymczasowy i ``os.replace``.
Katalog istniejącego runu nie jest nadpisywany bez jawnej zgody.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import subprocess
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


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


def infer_data_version(input_path: Path) -> str:
    """Wyprowadza wersję danych z nazwy pliku.

    ``full-2026-11-01.csv`` daje ``otomoto-2026-11-01``. Dla plików bez daty
    i prefiksu ``full-`` używana jest nazwa bez rozszerzenia; wywołujący może
    podać ``--data-version`` jawnie.
    """
    stem = input_path.stem
    date = re.search(r"(\d{4}-\d{2}-\d{2})", stem)
    if date and stem.startswith("full-"):
        return f"otomoto-{date.group(1)}"
    if date:
        return stem
    return stem


def make_run_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{stamp}-{secrets.token_hex(4)}"


def relative_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    # newline="" zapobiega podwójnemu CR, gdy pandas zwraca już ``\r\n``.
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        handle.write(text)
    os.replace(temporary, path)


def write_bytes_atomic(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(payload)
    os.replace(temporary, path)


def write_run(
    directory: Path,
    *,
    run_metadata: dict[str, object],
    files: dict[str, str | bytes],
    allow_overwrite: bool = False,
) -> Path:
    """Zapisuje pliki runu i ``run.json``; domyślnie nie nadpisuje katalogu.

    ``files`` mapuje nazwę pliku na gotową treść (np. CSV). ``run.json`` jest
    zapisywany jako ostatni, po poprawnym zapisaniu wyników.
    """
    if directory.exists() and any(directory.iterdir()) and not allow_overwrite:
        raise FileExistsError(
            f"katalog runu już istnieje i nie jest pusty: {directory}; "
            "użyj innego katalogu albo --allow-overwrite"
        )

    directory.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        if isinstance(content, bytes):
            write_bytes_atomic(directory / name, content)
        else:
            write_text_atomic(directory / name, content)
    write_text_atomic(
        directory / "run.json",
        json.dumps(run_metadata, ensure_ascii=False, indent=2) + "\n",
    )
    return directory


def build_run_metadata(
    *,
    run_id: str,
    data_version: str,
    method: str,
    methods: list[str],
    input_path: Path,
    test_size: float,
    seed: int,
    alpha: float,
    created_at: str,
) -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "run_id": run_id,
        "data_version": data_version,
        "method": method,
        "methods": methods,
        "input_path": relative_path(input_path),
        "input_sha256": sha256_file(input_path),
        "test_size": float(test_size),
        "seed": int(seed),
        "alpha": float(alpha),
        "code_commit": git_commit(),
        "created_at": created_at,
        "outputs": {
            "comparison": "comparison.csv",
            "observations": "observations.csv",
        },
        "status": "completed",
    }
