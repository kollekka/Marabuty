#!/usr/bin/env python3
"""Pomiar fragmentu ``src.method.prepare_history`` na stałej próbce.

Skrypt mierzy czas walidacji i normalizacji historii, a nie całego uczenia
Ridge, żeby zmiana fragmentu nie była ukryta za kosztem dopasowania modelu.
Odcisk ramki (hash wartości) pozwala sprawdzić, że wynik przygotowania danych
nie zmienił się między wersjami.

Uruchomienie::

    python scripts/benchmark_method.py data/processed/full-2026-11-01.csv \
        --rows 20000 --repeats 5
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.method import prepare_history


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Mierzy czas przygotowania historii w src/method.py."
    )
    parser.add_argument("input", type=Path, help="plik CSV z historią ogłoszeń")
    parser.add_argument(
        "--rows",
        type=int,
        default=20000,
        help="liczba pierwszych wierszy do próbki (domyślnie 20000)",
    )
    parser.add_argument(
        "--repeats",
        type=int,
        default=5,
        help="liczba pomiarów po rozgrzewce (domyślnie 5)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.input.is_file():
        print(f"Błąd: nie znaleziono pliku wejściowego: {args.input}", file=sys.stderr)
        return 1
    if args.rows < 1:
        print("Błąd: --rows musi być dodatnie", file=sys.stderr)
        return 1
    if args.repeats < 1:
        print("Błąd: --repeats musi być dodatnie", file=sys.stderr)
        return 1

    history = pd.read_csv(
        args.input,
        encoding="utf-8-sig",
        nrows=args.rows,
        low_memory=False,
    )
    if len(history) < 1:
        print("Błąd: próbka jest pusta", file=sys.stderr)
        return 1

    prepared = prepare_history(history)
    fingerprint = int(pd.util.hash_pandas_object(prepared, index=True).sum())

    times_ms: list[float] = []
    for _ in range(args.repeats):
        start = time.perf_counter()
        prepared = prepare_history(history)
        times_ms.append((time.perf_counter() - start) * 1000.0)

    median_ms = statistics.median(times_ms)
    print(f"Plik: {args.input}")
    print(f"Wiersze: {len(history)}")
    print(f"Kolumny po przygotowaniu: {len(prepared.columns)}")
    print(f"Powtórzenia: {args.repeats}")
    print(
        "Przygotowanie historii [ms]: "
        f"min {min(times_ms):.2f}, mediana {median_ms:.2f}, "
        f"średnia {statistics.mean(times_ms):.2f}, max {max(times_ms):.2f}"
    )
    print(f"Odcisk ramki: {fingerprint}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
