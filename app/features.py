"""Wspólny kontrakt cech modelu wyceny.

``MODEL_FEATURES`` opisuje model produkcyjny (LightGBM). Kolejność jest
częścią kontraktu: manifest i runtime porównują listę cech. ``RIDGE_FEATURES``
zawiera zestaw używany przez model odniesienia Ridge w eksperymentach Lab 4.
"""

from __future__ import annotations

CONDITION_FLAGS = [
    "damaged",
    "registered_pl",
    "first_owner",
    "no_accident",
    "service_aso",
    "imported",
]

NUMERIC_FEATURES = [
    "year",
    "mileage_km",
    "engine_cc",
    "engine_power_km",
    *CONDITION_FLAGS,
]

CATEGORICAL_FEATURES = [
    "make",
    "model",
    "fuel_type",
    "gearbox",
    "transmission",
    "body_type",
    "region",
]

MODEL_FEATURES = [*NUMERIC_FEATURES, *CATEGORICAL_FEATURES]

RIDGE_NUMERIC_FEATURES = [
    "year",
    "mileage_km",
    "engine_cc",
    "engine_power_km",
]

RIDGE_CATEGORICAL_FEATURES = [
    "make",
    "model",
    "fuel_type",
    "gearbox",
    "transmission",
    "body_type",
    "new_used",
    "region",
]

RIDGE_FEATURES = [*RIDGE_NUMERIC_FEATURES, *RIDGE_CATEGORICAL_FEATURES]

_TRANSMISSION_ALIASES = {
    "na przednie koła": "Na przednie koła",
    "na tylne koła": "Na tylne koła",
    "4x4 (stały)": "4x4 (stały)",
    "4x4 (dołączany automatycznie)": "4x4 (dołączany automatycznie)",
    "4x4 (dołączany ręcznie)": "4x4 (dołączany ręcznie)",
    "nieznana": "Nieznana",
}


def normalize_transmission(value: object) -> object:
    """Ujednolica wartość napędu do postaci występującej w danych."""
    if value is None:
        return None
    text = str(value).strip()
    if text.lower().startswith("napęd "):
        text = text[len("napęd ") :].strip()
    return _TRANSMISSION_ALIASES.get(text.lower(), text)
