"""Kalibracja przedziału niepewności prognozy ceny (R2).

Metoda: split conformal na resztach w skali ``log1p(price_pln)``. Pipeline
uczy się na zbiorze treningowym, kalibrator wyznacza kwantyl bezwzględnych
reszt na osobnym zbiorze kalibracyjnym, a zbiór testowy służy wyłącznie do
raportowania pokrycia i szerokości przedziału. Dzięki temu kalibracja nie
korzysta z danych testowych.

Przedział jest symetryczny w logarytmie ceny:

    log1p(lower) = log1p(point) - q
    log1p(upper) = log1p(point) + q

gdzie ``q`` to skorygowany skończoną próbą kwantyl reszt. Taka konstrukcja
daje granice dodatnie i zawsze zawiera prognozę punktową. Pokrycie nominalne
jest parametrem manifestu (``interval_coverage``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class LogResidualIntervalCalibrator:
    """Kalibrator przedziału oparty na kwantylu reszt w skali log1p."""

    residual_quantile: float
    coverage: float
    calibration_rows: int
    method: str = "split_conformal_log_residual"

    def __post_init__(self) -> None:
        if not math.isfinite(self.residual_quantile) or self.residual_quantile < 0:
            raise ValueError("kwantyl reszt musi być skończoną nieujemną liczbą")
        if not math.isfinite(self.coverage) or not 0 < self.coverage < 1:
            raise ValueError("pokrycie musi być w przedziale (0, 1)")
        if self.calibration_rows <= 0:
            raise ValueError("liczba wierszy kalibracyjnych musi być dodatnia")

    @classmethod
    def from_residuals(
        cls,
        log_residuals: np.ndarray | pd.Series,
        coverage: float,
        *,
        calibration_rows: int | None = None,
    ) -> "LogResidualIntervalCalibrator":
        """Dopasowuje kwantyl do bezwzględnych reszt ``log1p``.

        Stosujemy kwantyl zgodny z poprawną kalibracją conformal dla
        skończonej próby: rząd ``ceil((n + 1) * coverage)``. Jeśli rząd
        przekracza liczbę obserwacji, używamy największej reszty.
        """
        residuals = np.asarray(log_residuals, dtype=float).ravel()
        if residuals.size == 0:
            raise ValueError("brak reszt do kalibracji")
        if not np.all(np.isfinite(residuals)):
            raise ValueError("reszty kalibracyjne muszą być skończone")
        residuals = np.abs(residuals)
        if not math.isfinite(coverage) or not 0 < coverage < 1:
            raise ValueError("pokrycie musi być w przedziale (0, 1)")

        n = int(residuals.size)
        rank = min(n, max(1, math.ceil((n + 1) * coverage)))
        quantile = float(np.sort(residuals)[rank - 1])
        return cls(
            residual_quantile=quantile,
            coverage=coverage,
            calibration_rows=int(calibration_rows or n),
        )

    def predict_interval(
        self,
        point_prediction_pln: float,
        feature_frame: pd.DataFrame | None = None,
    ) -> tuple[float, float]:
        """Zwraca dodatnie granice przedziału zawierające prognozę punktową.

        ``feature_frame`` jest częścią kontraktu ``IntervalCalibrator``, ale
        ta metoda nie zależy od cech — reszty są globalne.
        """
        try:
            point = float(point_prediction_pln)
        except (TypeError, ValueError) as error:
            raise ValueError("prognoza punktowa musi być liczbą") from error
        if not math.isfinite(point) or point <= 0:
            raise ValueError("prognoza punktowa musi być skończoną dodatnią liczbą")

        log_point = math.log1p(point)
        lower = math.expm1(log_point - self.residual_quantile)
        upper = math.expm1(log_point + self.residual_quantile)

        # expm1 może dać wartość <= 0 tylko dla bardzo szerokich przedziałów;
        # w takim przypadku zatrzymujemy dodatnią granicę blisko zera.
        if not math.isfinite(lower) or lower <= 0:
            lower = min(point, 1.0)
        if not math.isfinite(upper):
            upper = point
        lower = min(lower, point)
        upper = max(upper, point)
        return float(lower), float(upper)
