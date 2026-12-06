"""Kalibracja przedziału niepewności prognozy (split conformal).

Artefakt modelu produkcyjnego zawiera ``MondrianLogConformalCalibrator``:
osobny kwantyl bezwzględnych reszt w skali ``log1p`` dla pięciu pasm
prognozowanej ceny. Dzięki temu szerokość przedziału rośnie razem z ceną
samochodu, a tanie auta nie dostają dolnej granicy 1 PLN.

``SplitConformalCalibrator`` pozostaje w module jako kalibrator modelu
odniesienia Ridge z eksperymentów Lab 4 (jeden globalny kwantyl w PLN).

Runtime wywołuje ``predict_interval(point_prediction_pln, feature_frame)``
i wymaga skończonych, dodatnich granic zawierających prognozę punktową.
Reszty są liczone wyłącznie na osobnym zbiorze kalibracyjnym.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class SplitConformalCalibrator:
    """Kwantyl bezwzględnych reszt w PLN i nominalne pokrycie."""

    absolute_residual_quantile_pln: float
    coverage: float

    @classmethod
    def fit(
        cls,
        actual_pln: Sequence[float],
        predicted_pln: Sequence[float],
        *,
        coverage: float = 0.8,
    ) -> "SplitConformalCalibrator":
        if not 0 < coverage < 1:
            raise ValueError("coverage musi być w przedziale (0, 1)")

        actual = np.asarray(actual_pln, dtype=float)
        predicted = np.asarray(predicted_pln, dtype=float)
        if actual.size == 0 or actual.size != predicted.size:
            raise ValueError("rzeczywiste i przewidywane ceny muszą mieć równą, niezerową długość")
        if not (np.isfinite(actual).all() and np.isfinite(predicted).all()):
            raise ValueError("reszty kalibracji muszą być skończone")
        if (predicted <= 0).any():
            raise ValueError("prognozy kalibracji muszą być dodatnie")

        residuals = np.abs(actual - predicted)
        quantile = float(np.quantile(residuals, coverage, method="higher"))
        return cls(max(0.0, quantile), float(coverage))

    def predict_interval(
        self, point_prediction_pln: float, feature_frame: pd.DataFrame
    ) -> tuple[float, float]:
        point = float(point_prediction_pln)
        quantile = float(self.absolute_residual_quantile_pln)
        if not math.isfinite(point) or point <= 0:
            raise ValueError("prognoza punktowa musi być skończoną dodatnią liczbą")
        if not math.isfinite(quantile) or quantile < 0:
            raise ValueError("kwantyl reszt musi być skończoną nieujemną liczbą")

        lower = max(1.0, point - quantile)
        upper = point + quantile
        if lower > point or upper < point:
            raise ValueError("przedział musi zawierać prognozę punktową")
        return float(lower), float(upper)


DEFAULT_MONDRIAN_EDGES_PLN = (15_000.0, 30_000.0, 60_000.0, 120_000.0)


@dataclass(frozen=True)
class MondrianLogConformalCalibrator:
    """Kwantyle reszt w log-space, osobno dla pasm prognozowanej ceny."""

    edges_pln: tuple[float, ...]
    quantiles_log: tuple[float, ...]
    coverage: float

    def __post_init__(self) -> None:
        if not 0 < self.coverage < 1:
            raise ValueError("coverage musi być w przedziale (0, 1)")
        if len(self.quantiles_log) != len(self.edges_pln) + 1:
            raise ValueError("liczba kwantyli musi być o jeden większa niż liczba progów")
        edges = tuple(float(edge) for edge in self.edges_pln)
        if any(not math.isfinite(edge) or edge <= 0 for edge in edges):
            raise ValueError("progi przedziału muszą być skończonymi dodatnimi liczbami")
        if list(edges) != sorted(edges) or len(set(edges)) != len(edges):
            raise ValueError("progi przedziału muszą być rosnące")
        quantiles = tuple(float(value) for value in self.quantiles_log)
        if any(not math.isfinite(value) or value < 0 for value in quantiles):
            raise ValueError("kwantyle reszt muszą być skończonymi nieujemnymi liczbami")
        object.__setattr__(self, "edges_pln", edges)
        object.__setattr__(self, "quantiles_log", quantiles)
        object.__setattr__(self, "coverage", float(self.coverage))

    @classmethod
    def fit(
        cls,
        actual_pln: Sequence[float],
        predicted_pln: Sequence[float],
        *,
        coverage: float = 0.8,
        edges_pln: Sequence[float] = DEFAULT_MONDRIAN_EDGES_PLN,
    ) -> "MondrianLogConformalCalibrator":
        if not 0 < coverage < 1:
            raise ValueError("coverage musi być w przedziale (0, 1)")

        actual = np.asarray(actual_pln, dtype=float)
        predicted = np.asarray(predicted_pln, dtype=float)
        if actual.size == 0 or actual.size != predicted.size:
            raise ValueError("rzeczywiste i przewidywane ceny muszą mieć równą, niezerową długość")
        if not (np.isfinite(actual).all() and np.isfinite(predicted).all()):
            raise ValueError("reszty kalibracji muszą być skończone")
        if (actual <= 0).any() or (predicted <= 0).any():
            raise ValueError("ceny kalibracji muszą być dodatnie")

        edges = tuple(float(edge) for edge in edges_pln)
        bands = np.digitize(predicted, edges, right=False)
        residuals = np.abs(np.log1p(actual) - np.log1p(predicted))
        global_quantile = float(np.quantile(residuals, coverage, method="higher"))
        quantiles = []
        for band in range(len(edges) + 1):
            mask = bands == band
            if mask.any():
                value = float(np.quantile(residuals[mask], coverage, method="higher"))
            else:
                value = global_quantile
            quantiles.append(max(0.0, value))
        return cls(edges_pln=edges, quantiles_log=tuple(quantiles), coverage=float(coverage))

    def predict_interval(
        self, point_prediction_pln: float, feature_frame: pd.DataFrame | None
    ) -> tuple[float, float]:
        point = float(point_prediction_pln)
        if not math.isfinite(point) or point <= 0:
            raise ValueError("prognoza punktowa musi być skończoną dodatnią liczbą")

        band = int(np.digitize([point], self.edges_pln, right=False)[0])
        quantile = float(self.quantiles_log[band])
        log_point = math.log1p(point)
        lower = max(1.0, math.expm1(log_point - quantile))
        upper = math.expm1(log_point + quantile)
        if not (math.isfinite(lower) and math.isfinite(upper)):
            raise ValueError("granice przedziału muszą być skończone")
        if lower > point or upper < point:
            raise ValueError("przedział musi zawierać prognozę punktową")
        return float(lower), float(upper)
