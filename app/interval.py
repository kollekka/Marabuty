"""Kalibracja przedziału niepewności prognozy (split conformal).

Kalibrator jest zapisywany razem z pipeline'em w artefakcie joblib. Runtime
wywołuje ``predict_interval(point_prediction_pln, feature_frame)`` i wymaga
skończonych, dodatnich granic zawierających prognozę punktową.

Metoda jest wstępna: kwantyl bezwzględnych reszt z osobnego zbioru
kalibracyjnego. Poziom pokrycia i metodę trzeba zweryfikować na pełnym
zbiorze (zadanie #4). Kalibrator nie używa cech z przyszłości: reszty liczone
są tylko na wierszach kalibracyjnych, a model jest dopasowany na train.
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
