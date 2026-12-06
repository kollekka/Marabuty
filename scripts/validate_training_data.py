#!/usr/bin/env python3
"""Walidacja danych treningowych przed dopuszczeniem ich do treningu.

Walidator jest celowo oddzielony od ``app/runtime.py``. Sprawdza dane
treningowe (plik CSV), a nie pojedyncze żądanie predykcji. Dzięki temu
błędny plik zatrzymuje trening, zanim powstanie artefakt modelu.

Sprawdzane reguły:

- dokładnie kolumny ``MODEL_FEATURES`` + ``price_pln`` + ``new_used``
  (opcjonalnie ``created_at``, jeśli ma być kontrolowana chronologia),
- brak braków w wymaganych kolumnach,
- skończoność liczb i zakresy: ``year`` 1950-2027,
  ``mileage_km`` 0-2 000 000, ``engine_cc`` 500-8 000,
  ``engine_power_km`` 20-2 000, ``price_pln`` > 0,
- wyłącznie ``new_used = Używane``,
- parsowalne ``created_at``; opcjonalnie niemalejąca kolejność dat.

Uruchomienie::

    python scripts/validate_training_data.py data/processed/full-2026-11-01.csv
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.features import CONDITION_FLAGS, MODEL_FEATURES  # noqa: E402

TARGET = "price_pln"
REQUIRED_COLUMNS = [*MODEL_FEATURES, TARGET, "new_used"]
OPTIONAL_COLUMNS = ["created_at"]
USED_LABEL = "Używane"

NUMERIC_RANGES: dict[str, tuple[float, float]] = {
    "year": (1950, 2027),
    "mileage_km": (0, 2_000_000),
    "engine_cc": (500, 8_000),
    "engine_power_km": (20, 2_000),
}

INTEGER_COLUMNS = ["year", "mileage_km", "engine_cc", "engine_power_km"]
TEXT_COLUMNS = [
    "make",
    "model",
    "fuel_type",
    "gearbox",
    "transmission",
    "body_type",
    "region",
]


class TrainingDataError(ValueError):
    """Dane treningowe naruszają ustalony kontrakt."""


def _column_list(columns: list[str]) -> str:
    return ", ".join(columns)


def _examples(series: pd.Series, mask: pd.Series, limit: int = 5) -> str:
    values = series.loc[mask].head(limit).astype(str).tolist()
    return ", ".join(repr(value) for value in values)


def _check_numeric(
    df: pd.DataFrame,
    column: str,
    minimum: float,
    maximum: float,
    *,
    integer: bool = False,
) -> None:
    values = pd.to_numeric(df[column], errors="coerce")
    missing = values.isna()
    if missing.any():
        raise TrainingDataError(
            f"Kolumna {column}: {int(missing.sum())} wartości nie jest liczbami "
            f"(przykłady: {_examples(df[column], missing)})."
        )

    # pd.notna uznaje inf za wartość obecną, dlatego skończoność sprawdzamy osobno.
    finite = values.map(lambda value: math.isfinite(float(value)))
    if not bool(finite.all()):
        raise TrainingDataError(
            f"Kolumna {column}: wykryto wartości nieskończone "
            f"(przykłady: {_examples(df[column], ~finite)})."
        )

    if integer:
        non_integer = (values % 1).ne(0)
        if bool(non_integer.any()):
            raise TrainingDataError(
                f"Kolumna {column}: wymagane liczby całkowite "
                f"(przykłady: {_examples(df[column], non_integer)})."
            )

    outside = (values < minimum) | (values > maximum)
    if bool(outside.any()):
        raise TrainingDataError(
            f"Kolumna {column}: {int(outside.sum())} wartości poza zakresem "
            f"{minimum:g}-{maximum:g} (przykłady: {_examples(df[column], outside)})."
        )


def validate_training_data(
    df: pd.DataFrame,
    *,
    allow_extra_columns: bool = False,
    require_chronology: bool = False,
) -> pd.DataFrame:
    """Sprawdza ramkę treningową i zwraca ją bez zmian.

    Podnosi :class:`TrainingDataError` z czytelnym opisem pierwszego
    naruszenia. Funkcja nie modyfikuje danych.
    """

    duplicated = list(df.columns[df.columns.duplicated()].unique())
    if duplicated:
        raise TrainingDataError(f"Zduplikowane kolumny: {_column_list(duplicated)}.")

    missing = [column for column in REQUIRED_COLUMNS if column not in df.columns]
    if missing:
        raise TrainingDataError(f"Brak wymaganych kolumn: {_column_list(missing)}.")

    if not allow_extra_columns:
        extra = [
            column
            for column in df.columns
            if column not in REQUIRED_COLUMNS and column not in OPTIONAL_COLUMNS
        ]
        if extra:
            raise TrainingDataError(
                f"Nadmiarowe kolumny: {_column_list(extra)}. "
                "Walidator przyjmuje wyłącznie MODEL_FEATURES + price_pln + new_used "
                "(opcjonalnie created_at)."
            )

    if df.empty:
        raise TrainingDataError("Plik treningowy nie zawiera żadnych wierszy.")

    missing_values = df[REQUIRED_COLUMNS].isna().sum()
    if int(missing_values.sum()) > 0:
        columns = [str(column) for column in missing_values[missing_values > 0].index]
        raise TrainingDataError(
            f"Braki wartości w kolumnach: {_column_list(columns)}. "
            "Uruchom najpierw scripts/prepare_data.py."
        )

    for column in TEXT_COLUMNS:
        text = df[column].astype(str).str.strip()
        empty = text.eq("") | text.str.lower().eq("nan")
        if bool(empty.any()):
            raise TrainingDataError(
                f"Kolumna {column}: {int(empty.sum())} pustych wartości tekstowych."
            )

    for column, (minimum, maximum) in NUMERIC_RANGES.items():
        _check_numeric(
            df,
            column,
            minimum,
            maximum,
            integer=column in INTEGER_COLUMNS,
        )

    _check_numeric(df, TARGET, 0, float("inf"), integer=False)
    prices = pd.to_numeric(df[TARGET], errors="coerce")
    non_positive = prices <= 0
    if bool(non_positive.any()):
        raise TrainingDataError(
            f"Kolumna {TARGET}: cena musi być dodatnia "
            f"(przykłady: {_examples(df[TARGET], non_positive)})."
        )

    for column in CONDITION_FLAGS:
        values = pd.to_numeric(df[column], errors="coerce")
        invalid_flags = ~values.isin([0, 1])
        if bool(invalid_flags.any()):
            raise TrainingDataError(
                f"Kolumna {column}: wymagane wartości 0/1 "
                f"(przykłady: {_examples(df[column], invalid_flags)})."
            )

    invalid_scope = df["new_used"].astype(str).str.strip().ne(USED_LABEL)
    if bool(invalid_scope.any()):
        counts = df.loc[invalid_scope, "new_used"].astype(str).value_counts().to_dict()
        details = ", ".join(f"{value!r}: {count}" for value, count in sorted(counts.items()))
        raise TrainingDataError(
            "Zakres modelu obejmuje wyłącznie new_used = 'Używane'. "
            f"Odrzucono {int(invalid_scope.sum())} rekordów spoza zakresu ({details})."
        )

    if "created_at" in df.columns:
        parsed = pd.to_datetime(df["created_at"], errors="coerce", utc=True)
        invalid_dates = parsed.isna()
        if bool(invalid_dates.any()):
            raise TrainingDataError(
                f"Kolumna created_at: {int(invalid_dates.sum())} nieparsowalnych dat "
                f"(przykłady: {_examples(df['created_at'], invalid_dates)})."
            )
        if require_chronology:
            if not parsed.is_monotonic_increasing:
                raise TrainingDataError(
                    "Kolumna created_at nie jest uporządkowana niemalejąco, "
                    "a dla wielu migawek lub podziału czasowego wymagana jest chronologia."
                )
            days = pd.DatetimeIndex(sorted(parsed.dt.floor("D").unique()))
            if len(days) > 1:
                expected = pd.date_range(days.min(), days.max(), freq="D")
                gaps = expected.difference(days)
                if len(gaps) > 0:
                    examples = ", ".join(day.date().isoformat() for day in gaps[:5])
                    raise TrainingDataError(
                        f"Kolumna created_at nie jest ciągła; brakuje {len(gaps)} dni "
                        f"(przykłady: {examples})."
                    )

    return df


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Waliduje plik CSV przed treningiem modelu wyceny samochodów."
    )
    parser.add_argument("input", type=Path, help="plik CSV z danymi treningowymi")
    parser.add_argument(
        "--strict-columns",
        action="store_true",
        help=(
            "odrzuca każdą kolumnę poza MODEL_FEATURES + price_pln "
            "(trening i tak waliduje po projekcji do tych kolumn)"
        ),
    )
    parser.add_argument(
        "--filter-used",
        action="store_true",
        help=(
            "przed walidacją odrzuca wiersze new_used != Używane; "
            "przydatne dla pełnego pliku zawierającego też Nowość"
        ),
    )
    parser.add_argument(
        "--require-chronology",
        action="store_true",
        help="wymaga niemalejącej kolejności created_at (dla wielu migawek)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    if not args.input.is_file():
        print(f"Błąd: nie znaleziono pliku wejściowego: {args.input}", file=sys.stderr)
        return 1

    try:
        df = pd.read_csv(args.input, encoding="utf-8-sig", low_memory=False)
        if args.filter_used:
            labels = df["new_used"].astype(str).str.strip()
            unexpected = sorted(set(labels.unique()) - {USED_LABEL, "Nowość"})
            if unexpected:
                raise TrainingDataError(
                    "Nieznane wartości new_used: "
                    + ", ".join(repr(value) for value in unexpected)
                )
            dropped = int((~labels.eq(USED_LABEL)).sum())
            df = df.loc[labels.eq(USED_LABEL)].copy()
            print(f"Filtr new_used: odrzucono {dropped} wierszy spoza 'Używane'.")
        validate_training_data(
            df,
            allow_extra_columns=not args.strict_columns,
            require_chronology=args.require_chronology,
        )
    except TrainingDataError as error:
        print(f"Błąd walidacji: {error}", file=sys.stderr)
        return 1

    print(f"Plik:     {args.input}")
    print(f"Wiersze:  {len(df)}")
    print(f"Kolumny:  {len(df.columns)}")
    if "created_at" in df.columns:
        dates = pd.to_datetime(df["created_at"], errors="coerce", utc=True)
        print(f"created_at: {dates.min().isoformat()} .. {dates.max().isoformat()}")
    print("Wynik: PASS")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
