"""Prognoza ceny ofertowej metodą Ridge z ``docs/experiment.md``.

Kontrakt funkcji :func:`forecast`:

- wejście: ``history`` — ogłoszenia dostępne przed prognozą (bez bieżącego
  wiersza i bez wierszy z przyszłości) oraz ``vehicle`` — cechy jednego auta;
- metoda: ``Ridge(alpha=1.0)`` na ``log1p(price_pln)``, z imputacją medianą
  i najczęstszą wartością oraz one-hot encodingiem dopasowanym tylko na
  ``history``;
- wyjście: cena w PLN jako skończona, dodatnia liczba (minimum 1 PLN).

Funkcja nie czyta plików i nie korzysta z usług zewnętrznych. Informacja
z przyszłości nie wycieka, bo:

1. preprocessing i model są dopasowywane wyłącznie na ``history``,
2. ``price_pln`` nie jest cechą wejściową pojazdu — jest ignorowany, nawet
   jeśli znajdzie się w ``vehicle``,
3. funkcja nie dokłada ``vehicle`` do historii ani nie używa jego ceny.

Historia może zawierać brakujące cechy — pipeline uzupełnia je wartościami
z train. Braki w ``price_pln`` są błędem, bo celu nie wolno imputować.
"""

from __future__ import annotations

import math
from collections.abc import Mapping

import numpy as np
import pandas as pd

from app.modeling import (
    CATEGORICAL_FEATURES,
    RIDGE_FEATURES,
    NUMERIC_FEATURES,
    TARGET,
    build_pipeline,
)
from src.data_loader import VALUE_RANGES

MIN_HISTORY_ROWS = 20

__all__ = ["MIN_HISTORY_ROWS", "forecast", "prepare_history"]


def _is_missing(value: object) -> bool:
    """Czy wartość jest brakiem, ale nie listą ani innym obiektem złożonym."""

    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    try:
        result = pd.isna(value)
    except (TypeError, ValueError):
        return False
    return bool(result) if isinstance(result, (bool, np.bool_)) else False


def _normalize_categories(series: pd.Series) -> pd.Series:
    """Przycina białe znaki i zamienia pusty napis na brak wartości."""

    values = series.astype("string").str.strip()
    return values.mask(values.eq(""), pd.NA)


def _format_examples(values: pd.Series, limit: int = 5) -> str:
    examples = values.dropna().astype(str).unique()[:limit]
    return ", ".join(repr(value) for value in examples)


def prepare_history(
    history: pd.DataFrame,
    *,
    min_rows: int = MIN_HISTORY_ROWS,
) -> pd.DataFrame:
    """Waliduje historię i zwraca kopię kolumn w typach wymaganych przez model.

    Funkcja nie imputuje braków i nie zmienia kolejności wierszy. Brak
    wymaganej kolumny, za krótka lub pusta historia, tekst w kolumnie
    liczbowej, cena niedodatnia albo nieskończona kończą się ``ValueError``.
    """

    if not isinstance(history, pd.DataFrame):
        raise ValueError("Historia musi być ramką pandas.DataFrame")
    if history.empty:
        raise ValueError(
            f"Historia jest pusta; przekaż co najmniej {MIN_HISTORY_ROWS} wierszy"
        )
    duplicate_columns = history.columns[history.columns.duplicated()].tolist()
    if duplicate_columns:
        raise ValueError(
            "Historia zawiera zduplikowane kolumny: "
            + ", ".join(str(column) for column in duplicate_columns)
        )

    required = [TARGET, *RIDGE_FEATURES]
    missing_columns = [column for column in required if column not in history.columns]
    if missing_columns:
        raise ValueError(
            "Brak wymaganych kolumn w historii: " + ", ".join(missing_columns)
        )
    if isinstance(min_rows, bool) or not isinstance(min_rows, int) or min_rows < 1:
        raise ValueError("min_rows musi być dodatnią liczbą całkowitą")
    if len(history) < min_rows:
        raise ValueError(
            f"Za krótka historia: {len(history)} wierszy, "
            f"wymagane co najmniej {min_rows}"
        )

    prices = pd.to_numeric(history[TARGET], errors="coerce")
    invalid_prices = history[TARGET].notna() & prices.isna()
    if invalid_prices.any():
        raise ValueError(
            f"Kolumna '{TARGET}' zawiera {int(invalid_prices.sum())} wartości "
            f"nieliczbowych (np. {_format_examples(history.loc[invalid_prices, TARGET])})"
        )
    if prices.isna().any():
        raise ValueError(
            f"Kolumna '{TARGET}' zawiera {int(prices.isna().sum())} braków wartości"
        )
    price_values = prices.to_numpy(dtype=float)
    if not np.isfinite(price_values).all():
        raise ValueError(f"Kolumna '{TARGET}' zawiera wartości nieskończone")
    if (price_values <= 0).any():
        raise ValueError(
            f"Kolumna '{TARGET}' zawiera {int((price_values <= 0).sum())} "
            "cen niedodatnich"
        )

    # Konwersja z walidacji jest wielokrotnego użytku: nie powtarzamy
    # ``pd.to_numeric`` przy budowaniu ramki dla pipeline'u.
    numeric_values: dict[str, pd.Series] = {TARGET: prices}
    for column in NUMERIC_FEATURES:
        values = pd.to_numeric(history[column], errors="coerce")
        invalid = history[column].notna() & values.isna()
        if invalid.any():
            raise ValueError(
                f"Kolumna '{column}' zawiera {int(invalid.sum())} wartości "
                f"nieliczbowych (np. {_format_examples(history.loc[invalid, column])})"
            )
        if values.notna().sum() == 0:
            raise ValueError(f"Kolumna '{column}' nie ma żadnej wartości liczbowej")
        finite_values = values.dropna().to_numpy(dtype=float)
        if not np.isfinite(finite_values).all():
            raise ValueError(f"Kolumna '{column}' zawiera wartości nieskończone")
        numeric_values[column] = values

    categorical_values: dict[str, pd.Series] = {}
    for column in CATEGORICAL_FEATURES:
        values = _normalize_categories(history[column])
        if values.notna().sum() == 0:
            raise ValueError(f"Kolumna '{column}' nie ma żadnej wartości")
        categorical_values[column] = values

    clean = history.loc[:, [TARGET, *RIDGE_FEATURES]].copy()
    for column, values in numeric_values.items():
        clean[column] = values.to_numpy(dtype=float)
    for column, values in categorical_values.items():
        clean[column] = values
    return clean


def _validate_vehicle(vehicle: Mapping[str, object]) -> None:
    if not isinstance(vehicle, Mapping):
        raise ValueError("Wejście pojazdu musi być mapowaniem cech")
    if not vehicle:
        raise ValueError("Puste wejście pojazdu; przekaż cechy auta")

    missing = [column for column in RIDGE_FEATURES if column not in vehicle]
    if missing:
        raise ValueError("Brakuje cech pojazdu: " + ", ".join(missing))

    for column in NUMERIC_FEATURES:
        value = vehicle[column]
        if _is_missing(value):
            continue
        try:
            numeric = float(value)
        except (TypeError, ValueError) as error:
            raise ValueError(f"Pole '{column}' musi być liczbą") from error
        if not math.isfinite(numeric):
            raise ValueError(f"Pole '{column}' musi być skończoną liczbą")
        minimum, maximum = VALUE_RANGES[column]
        if not minimum <= numeric <= maximum:
            raise ValueError(
                f"Pole '{column}' poza zakresem {minimum}-{maximum}: {numeric}"
            )

    for column in CATEGORICAL_FEATURES:
        value = vehicle[column]
        if _is_missing(value):
            continue
        if not isinstance(value, str):
            raise ValueError(f"Pole '{column}' musi być tekstem")
        if not value.strip():
            raise ValueError(f"Pole '{column}' nie może być puste")


def _vehicle_frame(vehicle: Mapping[str, object]) -> pd.DataFrame:
    row: dict[str, object] = {}
    for column in NUMERIC_FEATURES:
        value = vehicle[column]
        row[column] = float("nan") if _is_missing(value) else float(value)
    for column in CATEGORICAL_FEATURES:
        value = vehicle[column]
        if _is_missing(value):
            row[column] = None
        else:
            text = str(value).strip()
            row[column] = text or None
    return pd.DataFrame([row], columns=RIDGE_FEATURES)


def forecast(
    history: pd.DataFrame,
    vehicle: Mapping[str, object],
    *,
    alpha: float = 1.0,
    min_rows: int = MIN_HISTORY_ROWS,
) -> float:
    """Prognozuje cenę ofertową auta w PLN na podstawie historii ogłoszeń.

    ``history`` musi zawierać wyłącznie wiersze dostępne przed prognozą.
    ``vehicle`` musi mieć wszystkie klucze z ``RIDGE_FEATURES``; wartości
    brakujące (``None``/``NaN``) są imputowane z historii. Nieznane kategorie
    są ignorowane przez one-hot encoding, zgodnie z ``docs/experiment.md``.

    Zwraca skończoną cenę w PLN, nie mniejszą niż 1 PLN. Błędy danych
    wejściowych są zgłaszane jako ``ValueError``.
    """

    if isinstance(alpha, bool) or not isinstance(alpha, (int, float)):
        raise ValueError("alpha musi być liczbą")
    alpha_value = float(alpha)
    if not math.isfinite(alpha_value) or alpha_value < 0:
        raise ValueError("alpha musi być skończoną nieujemną liczbą")

    prepared = prepare_history(history, min_rows=min_rows)
    _validate_vehicle(vehicle)
    features = _vehicle_frame(vehicle)

    pipeline = build_pipeline(alpha=alpha_value, sparse_output=False)
    pipeline.fit(
        prepared[RIDGE_FEATURES],
        np.log1p(prepared[TARGET].to_numpy(dtype=float)),
    )
    prediction = float(np.expm1(pipeline.predict(features)[0]))
    if not math.isfinite(prediction):
        raise ValueError(f"Model zwrócił nieskończoną prognozę: {prediction!r}")
    return max(prediction, 1.0)
