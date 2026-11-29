#!/usr/bin/env python3
"""Wczytywanie i walidacja przetworzonego zbioru danych do treningu.

Kontrakt i kryteria odbioru opisuje ``docs/implementation.md`` (sekcja 1).
Loader dotyczy danych treningowych z ``data/processed/``; pojedyncze żądanie
UC-01 jest walidowane przez ``app/schemas.py``. Loader nie uzupełnia braków
ani nie podstawia wartości zastępczych - każdy problem kończy się wyjątkiem
``DataValidationError`` (dziedziczy po ``ValueError``).

Uruchomienie kontroli pliku::

    python -m src.data_loader data/processed/sample-clean.csv

Kod wyjścia 0 oznacza poprawny plik, kod 1 - błąd walidacji.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path
from typing import Iterable

import pandas as pd

DATE_COLUMN = "created_at"

# Cechy wymagane przez API oraz cel uczenia i klucze wiersza.
MODEL_FEATURES = [
    "year",
    "mileage_km",
    "engine_cc",
    "engine_power_km",
    "make",
    "model",
    "fuel_type",
    "gearbox",
    "transmission",
    "body_type",
    "new_used",
    "region",
]

REQUIRED_COLUMNS = ["id", DATE_COLUMN, "price_pln", *MODEL_FEATURES]

NUMERIC_COLUMNS = [
    "year",
    "mileage_km",
    "price_pln",
    "engine_cc",
    "engine_power_km",
    "door_count",
    "seats",
    "photo_count",
    "airbags_count",
]

# Zakresy dotyczą danych po czyszczeniu (``scripts/prepare_data.py``).
VALUE_RANGES = {
    "year": (1950, 2027),
    "mileage_km": (0, 2_000_000),
    "price_pln": (1_000, 5_000_000),
    "engine_cc": (500, 8_000),
    "engine_power_km": (20, 2_000),
}

ALLOWED_CATEGORIES = {
    "new_used": {"Używane", "Nowość"},
    # ``Półautomatyczna`` jest wartością kontraktu API, choć nie występuje
    # w obecnej migawce; patrz docs/data-dictionary.md.
    "gearbox": {"Manualna", "Automatyczna", "Półautomatyczna"},
}

FLAG_PREFIX = "has_"
BASE_FLAG_COLUMNS = [
    "damaged",
    "registered_pl",
    "first_owner",
    "no_accident",
    "service_aso",
    "imported",
]

DATE_PATTERN = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$"


class DataValidationError(ValueError):
    """Plik lub zawartość danych nie spełnia kontraktu wejścia."""


def _format_values(values: Iterable[object], limit: int = 5) -> str:
    shown = [repr(value) for value in list(values)[:limit]]
    return ", ".join(shown)


def _check_required_columns(df: pd.DataFrame) -> None:
    missing = [column for column in REQUIRED_COLUMNS if column not in df.columns]
    if missing:
        raise DataValidationError(
            f"Brak wymaganych kolumn: {', '.join(missing)}"
        )


def _check_numeric_columns(df: pd.DataFrame) -> None:
    for column in NUMERIC_COLUMNS:
        if column not in df.columns:
            continue
        values = pd.to_numeric(df[column], errors="coerce")
        invalid = df[column].notna() & values.isna()
        if invalid.any():
            examples = _format_values(df.loc[invalid, column].unique())
            raise DataValidationError(
                f"Kolumna '{column}': {int(invalid.sum())} wartości nieliczbowych "
                f"(np. {examples})"
            )
        missing = values.isna()
        if missing.any():
            raise DataValidationError(
                f"Kolumna '{column}': {int(missing.sum())} braków wartości; "
                "uruchom najpierw scripts/prepare_data.py"
            )
        minimum, maximum = VALUE_RANGES.get(column, (0, None))
        outside = (values < minimum) | (values > maximum if maximum is not None else False)
        if outside.any():
            examples = _format_values(values[outside].unique())
            raise DataValidationError(
                f"Kolumna '{column}': {int(outside.sum())} wartości poza zakresem "
                f"{minimum}-{maximum} (np. {examples})"
            )


def _check_flags(df: pd.DataFrame) -> None:
    flags = [column for column in df.columns if column.startswith(FLAG_PREFIX)]
    flags += [column for column in BASE_FLAG_COLUMNS if column in df.columns]
    for column in flags:
        values = pd.to_numeric(df[column], errors="coerce")
        invalid = df[column].notna() & ~values.isin([0, 1])
        if invalid.any():
            raise DataValidationError(
                f"Kolumna flagi '{column}' zawiera wartości spoza {{0, 1}}: "
                f"{int(invalid.sum())}"
            )


def _check_categories(df: pd.DataFrame) -> None:
    for column, allowed in ALLOWED_CATEGORIES.items():
        if column not in df.columns:
            continue
        values = df[column].astype("string").str.strip()
        invalid = df[column].notna() & ~values.isin(allowed)
        if invalid.any():
            examples = _format_values(values[invalid].unique())
            raise DataValidationError(
                f"Kolumna '{column}' zawiera niedozwolone kategorie: {examples}; "
                f"dozwolone: {', '.join(sorted(allowed))}"
            )


def _check_ids(df: pd.DataFrame, require_unique_id: bool) -> None:
    ids = df["id"]
    blank = ids.isna() | ids.astype("string").str.strip().eq("")
    if blank.any():
        raise DataValidationError(f"Kolumna 'id': {int(blank.sum())} pustych identyfikatorów")
    if require_unique_id:
        duplicates = ids.duplicated(keep="first")
        if duplicates.any():
            raise DataValidationError(
                f"Kolumna 'id': {int(duplicates.sum())} duplikatów; "
                "jeden wiersz ma odpowiadać jednemu ogłoszeniu"
            )


def _parse_bound(value: str | datetime | None, name: str) -> pd.Timestamp | None:
    if value is None:
        return None
    try:
        parsed = pd.to_datetime(value, errors="raise", utc=True)
    except (TypeError, ValueError) as error:
        raise DataValidationError(f"Niepoprawna wartość {name}: {value!r}") from error
    if pd.isna(parsed):
        raise DataValidationError(f"Niepoprawna wartość {name}: {value!r}")
    return parsed


def _check_dates(
    df: pd.DataFrame,
    *,
    min_created_at: str | datetime | None,
    max_created_at: str | datetime | None,
    require_ordered_dates: bool,
) -> None:
    raw = df[DATE_COLUMN]
    invalid_format = raw.isna() | ~raw.astype("string").str.match(DATE_PATTERN, na=False)
    parsed = pd.to_datetime(raw, errors="coerce", utc=True)
    invalid_format |= parsed.isna()
    if invalid_format.any():
        examples = _format_values(raw[invalid_format].unique())
        raise DataValidationError(
            f"Kolumna '{DATE_COLUMN}': {int(invalid_format.sum())} niepoprawnych dat "
            f"(oczekiwano ISO 8601, np. {examples})"
        )

    minimum = _parse_bound(min_created_at, "min_created_at")
    maximum = _parse_bound(max_created_at, "max_created_at")
    if minimum is not None and (parsed < minimum).any():
        raise DataValidationError(
            f"Kolumna '{DATE_COLUMN}': {int((parsed < minimum).sum())} dat przed "
            f"{minimum.isoformat()}"
        )
    if maximum is not None and (parsed > maximum).any():
        raise DataValidationError(
            f"Kolumna '{DATE_COLUMN}': {int((parsed > maximum).sum())} dat po "
            f"{maximum.isoformat()}"
        )
    if require_ordered_dates and not parsed.is_monotonic_increasing:
        raise DataValidationError(
            f"Kolumna '{DATE_COLUMN}' nie jest uporządkowana chronologicznie"
        )


def validate_dataset(
    df: pd.DataFrame,
    *,
    min_created_at: str | datetime | None = None,
    max_created_at: str | datetime | None = None,
    require_unique_id: bool = True,
    require_ordered_dates: bool = False,
) -> pd.DataFrame:
    """Sprawdza ramkę danych względem kontraktu i zwraca ją bez zmian.

    ``require_ordered_dates`` domyślnie jest wyłączone: UC-01 dotyczy
    pojedynczego auta, a migawka ogłoszeń nie jest szeregiem czasowym.
    Kontrolę porządku można włączyć dla danych treningowych z podziałem
    czasowym. ``min_created_at`` i ``max_created_at`` wyznaczają okno migawki
    i wykrywają daty spoza niego (np. literówkę roku).
    """

    if df.empty:
        raise DataValidationError("Plik nie zawiera żadnych rekordów")

    _check_required_columns(df)
    _check_numeric_columns(df)
    _check_flags(df)
    _check_categories(df)
    _check_ids(df, require_unique_id)
    _check_dates(
        df,
        min_created_at=min_created_at,
        max_created_at=max_created_at,
        require_ordered_dates=require_ordered_dates,
    )
    return df


def load_dataset(
    path: str | Path,
    *,
    min_created_at: str | datetime | None = None,
    max_created_at: str | datetime | None = None,
    require_unique_id: bool = True,
    require_ordered_dates: bool = False,
) -> pd.DataFrame:
    """Wczytuje CSV z ``data/processed/`` i waliduje go bez imputacji."""

    source = Path(path)
    if not source.is_file():
        raise DataValidationError(f"Nie znaleziono pliku wejściowego: {source}")

    try:
        df = pd.read_csv(source, encoding="utf-8-sig", low_memory=False)
    except pd.errors.EmptyDataError as error:
        raise DataValidationError(f"Plik jest pusty: {source}") from error
    except Exception as error:
        raise DataValidationError(f"Nie można wczytać pliku {source}: {error}") from error

    return validate_dataset(
        df,
        min_created_at=min_created_at,
        max_created_at=max_created_at,
        require_unique_id=require_unique_id,
        require_ordered_dates=require_ordered_dates,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Wczytuje i waliduje przetworzony zbiór danych do treningu."
    )
    parser.add_argument("input", type=Path, help="ścieżka do pliku CSV")
    parser.add_argument(
        "--min-created-at",
        default=None,
        help="dolna granica okna migawki dla created_at (ISO 8601)",
    )
    parser.add_argument(
        "--max-created-at",
        default=None,
        help="górna granica okna migawki dla created_at (ISO 8601)",
    )
    parser.add_argument(
        "--require-ordered-dates",
        action="store_true",
        help="wymaga niemalejącego porządku created_at",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        df = load_dataset(
            args.input,
            min_created_at=args.min_created_at,
            max_created_at=args.max_created_at,
            require_ordered_dates=args.require_ordered_dates,
        )
    except DataValidationError as error:
        print(f"Błąd: {error}", file=sys.stderr)
        return 1

    print(f"Plik: {args.input}")
    print(f"Rekordy: {len(df)}")
    print(f"Kolumny: {len(df.columns)}")
    print("Wynik: PASS")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
