from __future__ import annotations

import math

import pytest

from app.interval import LogResidualIntervalCalibrator


def test_calibrator_returns_positive_finite_interval_containing_point() -> None:
    calibrator = LogResidualIntervalCalibrator.from_residuals(
        [0.1, 0.2, 0.3, 0.4], coverage=0.75
    )

    lower, upper = calibrator.predict_interval(50_000.0)

    assert math.isfinite(lower) and math.isfinite(upper)
    assert 0 < lower <= 50_000.0 <= upper
    assert calibrator.calibration_rows == 4
    assert calibrator.method == "split_conformal_log_residual"


def test_calibrator_uses_conservative_finite_sample_rank() -> None:
    calibrator = LogResidualIntervalCalibrator.from_residuals(
        [0.01, 0.02, 0.03, 0.04, 0.05], coverage=0.5
    )

    # ceil((5 + 1) * 0.5) = 3 -> trzecia najmniejsza reszta.
    assert calibrator.residual_quantile == pytest.approx(0.03)


def test_calibrator_rejects_empty_or_non_finite_residuals() -> None:
    with pytest.raises(ValueError, match="brak reszt"):
        LogResidualIntervalCalibrator.from_residuals([], coverage=0.9)

    with pytest.raises(ValueError, match="skończone"):
        LogResidualIntervalCalibrator.from_residuals([0.1, float("inf")], coverage=0.9)


def test_calibrator_rejects_invalid_coverage_and_point() -> None:
    with pytest.raises(ValueError, match="pokrycie"):
        LogResidualIntervalCalibrator.from_residuals([0.1], coverage=1.0)

    calibrator = LogResidualIntervalCalibrator.from_residuals([0.1], coverage=0.9)
    with pytest.raises(ValueError, match="prognoza punktowa"):
        calibrator.predict_interval(float("nan"))
