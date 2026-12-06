#!/usr/bin/env python3
"""CLI eksportu pojedynczej wyceny UC-01 do pliku JSON.

Interfejs jest cienką warstwą nad ``app.runtime``. Przyjmuje ten sam JSON,
który trafia do ``POST /predict``, wywołuje prawdziwy artefakt modelu i zapisuje
wynik razem z parametrami wejściowymi, jednostką i wersjami artefaktów.

Uruchomienie::

    python -m src.main --input data/test/forecast-request.json \
        --output results/lab6/forecast.json

Istniejącego pliku nie nadpisuje bez ``--force``. Błąd wejścia, brak modelu
lub błąd predykcji kończy się kodem różnym od zera i nie tworzy pliku wyniku.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

from pydantic import ValidationError

from app.runtime import (
    ModelNotReady,
    PredictionFailure,
    PredictionRuntime,
    RuntimePrediction,
)
from app.schemas import PredictRequest, PredictResponse, PredictionInterval

logger = logging.getLogger(__name__)

RuntimeFactory = Callable[[Path], PredictionRuntime]


class ExportError(Exception):
    """Błąd interfejsu eksportu, który kończy CLI kodem różnym od zera."""


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Wycenia jeden używany samochód i zapisuje wynik do JSON."
    )
    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="JSON z parametrami auta i asking_price_pln (kontrakt POST /predict)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="ścieżka pliku JSON z wynikiem",
    )
    parser.add_argument(
        "--model-dir",
        type=Path,
        default=Path(os.environ.get("MODEL_DIR", "models")),
        help="katalog z price-lightgbm.joblib i manifest.json (domyślnie models)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="pozwala nadpisać istniejący plik wyniku",
    )
    return parser.parse_args(argv)


def _read_request(path: Path) -> PredictRequest:
    if not path.is_file():
        raise ExportError(f"Nie znaleziono pliku wejściowego: {path}")
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as error:
        raise ExportError(f"Nie można odczytać JSON z {path}: {error}") from error
    try:
        return PredictRequest.model_validate(raw)
    except ValidationError as error:
        problems = "; ".join(
            f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
            for item in error.errors()
        )
        raise ExportError(f"Niepoprawne dane wejściowe: {problems}") from error


def _check_output_path(input_path: Path, output_path: Path, force: bool) -> None:
    try:
        if input_path.resolve() == output_path.resolve():
            raise ExportError("Plik wyniku nie może być tym samym plikiem co wejście")
    except OSError:
        pass
    if output_path.exists() and not force:
        raise ExportError(
            f"Plik wyniku już istnieje: {output_path}; użyj --force, aby go nadpisać"
        )


def _comparison(asking_price_pln: float, prediction: RuntimePrediction) -> str:
    if asking_price_pln < prediction.lower_pln:
        return "below_estimate"
    if asking_price_pln > prediction.upper_pln:
        return "above_estimate"
    return "around_estimate"


def _build_payload(
    request: PredictRequest,
    prediction: RuntimePrediction,
) -> dict[str, object]:
    response = PredictResponse(
        estimated_price_pln=prediction.estimated_price_pln,
        prediction_interval_pln=PredictionInterval(
            lower=prediction.lower_pln,
            upper=prediction.upper_pln,
        ),
        asking_price_pln=request.asking_price_pln,
        comparison=_comparison(request.asking_price_pln, prediction),
        method=prediction.method,
        model_version=prediction.model_version,
        data_version=prediction.data_version,
    )
    return {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "input": request.model_dump(exclude_none=True),
        "result": response.model_dump(),
    }


def _write_json(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    try:
        temporary.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def run(
    input_path: Path,
    output_path: Path,
    *,
    model_dir: Path,
    force: bool = False,
    runtime_factory: Optional[RuntimeFactory] = None,
) -> dict[str, object]:
    """Wykonuje eksport i zwraca zapisany payload. Podnosi ``ExportError``."""

    _check_output_path(input_path, output_path, force)
    request = _read_request(input_path)
    factory = runtime_factory or PredictionRuntime.from_files
    try:
        runtime = factory(model_dir)
    except ModelNotReady as error:
        raise ExportError(f"Model wyceny nie jest gotowy: {error}") from error

    features = request.model_dump(exclude={"asking_price_pln"})
    try:
        prediction = runtime.predict(features)
    except PredictionFailure as error:
        raise ExportError(f"Nie udało się obliczyć wyceny: {error}") from error

    payload = _build_payload(request, prediction)
    _write_json(output_path, payload)
    return payload


def main(
    argv: Optional[list[str]] = None,
    runtime_factory: Optional[RuntimeFactory] = None,
) -> int:
    args = parse_args(argv)
    try:
        payload = run(
            args.input,
            args.output,
            model_dir=args.model_dir,
            force=args.force,
            runtime_factory=runtime_factory,
        )
    except (ExportError, OSError, ValueError) as error:
        logger.error("%s", error)
        return 1
    except Exception as error:  # pragma: no cover - awaryjna granica CLI
        logger.exception("Nieoczekiwany błąd eksportu: %s", error)
        return 1

    result = payload["result"]
    logger.info("Zapisano wynik: %s", args.output)
    logger.info(
        "Prognoza: %.2f PLN, przedział: %.2f-%.2f PLN, ocena: %s",
        result["estimated_price_pln"],
        result["prediction_interval_pln"]["lower"],
        result["prediction_interval_pln"]["upper"],
        result["comparison"],
    )
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
