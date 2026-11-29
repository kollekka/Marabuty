#!/usr/bin/env python3
"""Waliduje manifest modelu oraz pliki wynikowe i przetworzone.

Sprawdza reguły, których nie da się wyrazić w CSV/JSON: wymagane pola,
kolejność cech, zakresy, skończoność liczb, klucze, daty i SHA256.
Każda kontrola wypisuje PASS/FAIL, a kod wyjścia jest różny od zera przy
naruszeniu.

Uruchomienie::

    python scripts/validate_files.py --all
    python scripts/validate_files.py --manifest models/manifest.json
    python scripts/validate_files.py --results results/lab4
    python scripts/validate_files.py --run results/lab4
    python scripts/validate_files.py --processed data/processed/sample-clean.csv
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.validation import (
    ValidationReport,
    validate_manifest_file,
    validate_processed_file,
    validate_results_directory,
    validate_run_directory,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Waliduje manifest, run.json, comparison/observations i sample-clean.csv."
    )
    parser.add_argument("--manifest", type=Path, nargs="+", help="pliki manifest.json")
    parser.add_argument("--run", type=Path, nargs="+", help="katalogi z run.json lub pliki run.json")
    parser.add_argument("--results", type=Path, nargs="+", help="katalogi z comparison.csv i observations.csv")
    parser.add_argument("--processed", type=Path, nargs="+", help="pliki przetworzone, np. sample-clean.csv")
    parser.add_argument(
        "--snapshot",
        type=Path,
        default=None,
        help="opcjonalny plik migawki do sprawdzenia data_version manifestu",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="sprawdź znane artefakty w repozytorium (domyślnie, gdy nie podano celu)",
    )
    return parser.parse_args()


def run_directory(path: Path) -> Path:
    return path.parent if path.is_file() else path


def discover_targets() -> tuple[list[Path], list[Path], list[Path], list[Path]]:
    manifests: list[Path] = []
    runs: list[Path] = []
    results: list[Path] = []
    processed: list[Path] = []

    manifest = PROJECT_ROOT / "models" / "manifest.json"
    if manifest.is_file():
        manifests.append(manifest)

    seen_runs: set[Path] = set()
    for run_file in (PROJECT_ROOT / "results").glob("**/run.json"):
        directory = run_file.parent
        runs.append(directory)
        seen_runs.add(directory)
    for directory in (
        PROJECT_ROOT / "results" / "lab4",
        PROJECT_ROOT / "results" / "lab4" / "sensitivity",
    ):
        if (directory / "comparison.csv").is_file() and directory not in seen_runs:
            results.append(directory)

    sample = PROJECT_ROOT / "data" / "processed" / "sample-clean.csv"
    if sample.is_file():
        processed.append(sample)

    return manifests, runs, results, processed


def main() -> int:
    args = parse_args()
    manifests = list(args.manifest or [])
    runs = list(args.run or [])
    results = list(args.results or [])
    processed = list(args.processed or [])

    if args.all or not (manifests or runs or results or processed):
        discovered = discover_targets()
        manifests.extend(discovered[0])
        runs.extend(discovered[1])
        results.extend(discovered[2])
        processed.extend(discovered[3])

    reports: list[ValidationReport] = []
    known_run_ids: set[str] = set()

    for path in manifests:
        reports.append(validate_manifest_file(path, snapshot_path=args.snapshot))
    for path in runs:
        reports.append(validate_run_directory(run_directory(path), known_run_ids=known_run_ids))
    for path in results:
        reports.append(validate_results_directory(path))
    for path in processed:
        reports.append(validate_processed_file(path))

    if not reports:
        print("Błąd: nie znaleziono artefaktów do walidacji.", file=sys.stderr)
        return 1

    for report in reports:
        report.print()

    passed = sum(report.passed for report in reports)
    failed = sum(report.failed for report in reports)
    print(f"Kontrole: {passed} PASS, {failed} FAIL")
    print("Wynik końcowy: PASS" if failed == 0 else "Wynik końcowy: FAIL")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
