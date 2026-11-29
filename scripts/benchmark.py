#!/usr/bin/env python3
"""Pomiar czasu pojedynczej wyceny przez CLI ``python -m src.main``.

Zakres pomiaru obejmuje cały proces CLI: start interpretera, wczytanie
artefaktu, walidację wejścia, predykcję i zapis JSON. Nie obejmuje instalacji
zależności ani treningu modelu. Po rozgrzewce wykonywanych jest co najmniej
5 powtórzeń; zapisujemy każdy pomiar, a nie tylko najlepszy wynik.

Uruchomienie::

    python scripts/benchmark.py --repeats 5

Wynik trafia do ``results/lab7/timing.csv``. Jeśli plik istnieje, skrypt
odmawia nadpisania bez ``--force``.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = Path("data/test/forecast-request.json")
DEFAULT_OUTPUT = Path("results/lab7/timing.csv")
DEFAULT_CRITERION_SECONDS = 2.0
FIELDS = [
    "repeat",
    "n",
    "seconds",
    "python_version",
    "platform",
    "status",
    "exit_code",
    "estimated_price_pln",
]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Mierzy czas jednej wyceny wykonywanej przez CLI src.main."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="JSON żądania")
    parser.add_argument(
        "--model-dir",
        type=Path,
        default=Path("models"),
        help="katalog artefaktu modelu (domyślnie models)",
    )
    parser.add_argument("--repeats", type=int, default=5, help="liczba pomiarów po rozgrzewce")
    parser.add_argument("--warmup", type=int, default=1, help="liczba przebiegów rozgrzewkowych")
    parser.add_argument(
        "--criterion-seconds",
        type=float,
        default=DEFAULT_CRITERION_SECONDS,
        help="maksymalna dopuszczalna mediana czasu w sekundach",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="plik CSV z pomiarami (domyślnie results/lab7/timing.csv)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="pozwala nadpisać istniejący plik wyników",
    )
    return parser.parse_args(argv)


def _validate_args(args: argparse.Namespace) -> None:
    if args.repeats < 5:
        raise ValueError("--repeats musi być co najmniej 5")
    if args.warmup < 0:
        raise ValueError("--warmup nie może być ujemny")
    if not 0 < args.criterion_seconds < 60:
        raise ValueError("--criterion-seconds musi być w przedziale (0, 60)")
    if not args.input.is_file():
        raise FileNotFoundError(f"Nie znaleziono pliku wejściowego: {args.input}")
    if args.output.exists() and not args.force:
        raise FileExistsError(
            f"Plik wyników już istnieje: {args.output}; użyj --force, aby go nadpisać"
        )


def _run_once(input_path: Path, output_path: Path, model_dir: Path) -> tuple[int, float, float | None]:
    command = [
        sys.executable,
        "-m",
        "src.main",
        "--input",
        str(input_path),
        "--output",
        str(output_path),
        "--model-dir",
        str(model_dir),
        "--force",
    ]
    start = time.perf_counter()
    completed = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    elapsed = time.perf_counter() - start

    estimate: float | None = None
    if completed.returncode == 0 and output_path.is_file():
        try:
            payload = json.loads(output_path.read_text(encoding="utf-8"))
            result = payload["result"]
            estimate = float(result["estimated_price_pln"])
            lower = float(result["prediction_interval_pln"]["lower"])
            upper = float(result["prediction_interval_pln"]["upper"])
            if not (
                result["currency"] == "PLN"
                and estimate > 0
                and lower <= estimate <= upper
                and result["comparison"]
                in {"below_estimate", "around_estimate", "above_estimate"}
            ):
                estimate = None
        except (KeyError, TypeError, ValueError, json.JSONDecodeError):
            estimate = None

    return completed.returncode, elapsed, estimate


def _write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    try:
        with temporary.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        _validate_args(args)
    except (OSError, ValueError) as error:
        print(f"Błąd: {error}", file=sys.stderr)
        return 1

    hardware = f"{platform.platform()} / {platform.machine()} / {platform.processor() or 'CPU'}"
    python_version = platform.python_version()

    with tempfile.TemporaryDirectory(prefix="marabuty-benchmark-") as directory:
        temporary_output = Path(directory) / "forecast.json"

        for _ in range(args.warmup):
            code, _, _ = _run_once(args.input, temporary_output, args.model_dir)
            if code != 0:
                print("Błąd: przebieg rozgrzewkowy zakończył się kodem różnym od zera", file=sys.stderr)
                return 1

        rows: list[dict[str, object]] = []
        times: list[float] = []
        estimates: list[float] = []
        all_correct = True
        for repeat in range(1, args.repeats + 1):
            code, elapsed, estimate = _run_once(args.input, temporary_output, args.model_dir)
            correct = code == 0 and estimate is not None
            all_correct = all_correct and correct
            times.append(elapsed)
            if estimate is not None:
                estimates.append(estimate)
            rows.append(
                {
                    "repeat": repeat,
                    "n": 1,
                    "seconds": f"{elapsed:.6f}",
                    "python_version": python_version,
                    "platform": hardware,
                    "status": "PASS" if correct else "FAIL",
                    "exit_code": code,
                    "estimated_price_pln": "" if estimate is None else f"{estimate:.2f}",
                }
            )

    try:
        _write_csv(args.output, rows)
    except OSError as error:
        print(f"Błąd zapisu pomiarów: {error}", file=sys.stderr)
        return 1

    median = statistics.median(times)
    passed = all_correct and median <= args.criterion_seconds
    print(f"Plik wejściowy: {args.input}")
    print(f"Zakres pomiaru: CLI src.main (start procesu, model, predykcja, zapis)")
    print(f"Sprzęt: {hardware}")
    print(f"Python: {python_version}")
    print(f"Powtórzenia: {len(times)} (rozgrzewka: {args.warmup})")
    print(
        "Czas [s]: "
        f"min {min(times):.3f}, mediana {median:.3f}, "
        f"średnia {statistics.mean(times):.3f}, max {max(times):.3f}"
    )
    if estimates:
        print(f"Prognoza: {min(estimates):.2f}-{max(estimates):.2f} PLN")
    print(
        f"Kryterium: mediana <= {args.criterion_seconds:.2f} s -> "
        f"{'PASS' if passed else 'FAIL'}"
    )
    print(f"Zapisano: {args.output}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
