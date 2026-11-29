"""Walidacja manifestu modelu i plików wynikowych.

Reguły dotyczą plików, których nie da się wyegzekwować w CSV/JSON: typów,
skończoności liczb, kluczy, kolejności cech, wersji danych i istnienia
plików wskazanych w ``outputs``. Walidacja danych treningowych należy do #7;
tutaj sprawdzamy opublikowany ``sample-clean.csv`` oraz artefakty wynikowe.

Każda kontrola ma wynik PASS/FAIL i czytelny opis. CLI zwraca kod różny od
zera, jeśli którakolwiek kontrola nie przejdzie.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from app.modeling import MODEL_FEATURES
from app.run_metadata import PROJECT_ROOT, infer_data_version, sha256_file

MANIFEST_REQUIRED_FIELDS = {
    "model_version",
    "data_version",
    "method",
    "target_transform",
    "features",
    "scope",
    "interval_method",
    "interval_coverage",
}

RUN_REQUIRED_FIELDS = {
    "run_id",
    "data_version",
    "method",
    "methods",
    "input_path",
    "input_sha256",
    "test_size",
    "seed",
    "alpha",
    "code_commit",
    "created_at",
    "outputs",
    "status",
}

COMPARISON_COLUMNS = [
    "split",
    "test_size",
    "seed",
    "method",
    "n_train",
    "n_test",
    "mae_pln",
    "rmse_pln",
    "r2",
    "mape_pct",
]

OBSERVATION_COLUMNS = [
    "split",
    "row_index",
    "id",
    "make",
    "model",
    "year",
    "mileage_km",
    "price_pln",
    "baseline_pred_pln",
    "model_pred_pln",
    "baseline_abs_error_pln",
    "model_abs_error_pln",
    "baseline_ape_pct",
    "model_ape_pct",
]

PROCESSED_REQUIRED_COLUMNS = [
    "id",
    "created_at",
    "make",
    "model",
    "year",
    "mileage_km",
    "price_pln",
    "fuel_type",
    "gearbox",
    "transmission",
    "body_type",
    "city",
    "region",
    *MODEL_FEATURES,
]
PROCESSED_REQUIRED_COLUMNS = list(dict.fromkeys(PROCESSED_REQUIRED_COLUMNS))

PROCESSED_NUMERIC_COLUMNS = [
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
VALUE_RANGES = {
    "price_pln": (1_000.0, 5_000_000.0),
    "mileage_km": (0.0, 2_000_000.0),
    "year": (1950.0, 2027.0),
    "engine_cc": (500.0, 8_000.0),
    "engine_power_km": (20.0, 2_000.0),
}
BASE_FLAGS = [
    "damaged",
    "registered_pl",
    "first_owner",
    "no_accident",
    "service_aso",
    "imported",
]
ALLOWED_GEARBOX = {"Manualna", "Automatyczna"}
ALLOWED_NEW_USED = {"Używane", "Nowość"}

DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
DATE_ONLY_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
RUN_ID_PATTERN = re.compile(r"^\d{8}T\d{6}Z-[0-9a-f]{8}$")


@dataclass
class ValidationReport:
    """Zbiera kontrole dla jednego pliku lub katalogu."""

    name: str
    checks: list[tuple[str, bool, str]] = field(default_factory=list)

    def check(self, name: str, ok: bool, detail: str) -> bool:
        self.checks.append((name, bool(ok), detail))
        return bool(ok)

    @property
    def failed(self) -> int:
        return sum(1 for _, ok, _ in self.checks if not ok)

    @property
    def passed(self) -> int:
        return len(self.checks) - self.failed

    @property
    def ok(self) -> bool:
        return self.failed == 0

    def extend(self, other: "ValidationReport", prefix: str = "") -> None:
        for name, ok, detail in other.checks:
            self.check(f"{prefix}{name}", ok, detail)

    def print(self) -> None:
        print(f"=== {self.name} ===")
        for name, ok, detail in self.checks:
            print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")
        print(f"Kontrole: {self.passed} PASS, {self.failed} FAIL")
        print("Wynik: PASS" if self.ok else "Wynik: FAIL")
        print()


def _is_number(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _is_integer(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_valid_date(value: object) -> bool:
    if not isinstance(value, str) or not DATE_ONLY_PATTERN.fullmatch(value):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def _is_valid_datetime(value: object) -> bool:
    if not isinstance(value, str) or not DATE_PATTERN.fullmatch(value):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return False
    return True


def _is_sha256(value: object) -> bool:
    return isinstance(value, str) and bool(SHA256_PATTERN.fullmatch(value))


def _columns_ok(actual: list[str], expected: list[str]) -> tuple[bool, str]:
    missing = [column for column in expected if column not in actual]
    extra = [column for column in actual if column not in expected]
    if missing or extra:
        parts = []
        if missing:
            parts.append(f"brak: {', '.join(missing)}")
        if extra:
            parts.append(f"nadmiar: {', '.join(extra)}")
        return False, "; ".join(parts)
    if actual != expected:
        return False, "kolumny w innej kolejności niż w kontrakcie"
    return True, "zgodne z kontraktem"


def _numeric_frame(
    frame: pd.DataFrame, columns: list[str], report: ValidationReport, label: str
) -> pd.DataFrame | None:
    missing = [column for column in columns if column not in frame.columns]
    if missing:
        report.check(f"{label}: kolumny liczbowe", False, f"brak: {', '.join(missing)}")
        return None
    numeric = frame[columns].apply(pd.to_numeric, errors="coerce")
    invalid = int(numeric.isna().sum().sum())
    finite = bool(np.isfinite(numeric.to_numpy(dtype=float)).all())
    report.check(
        f"{label}: typy i skończoność",
        invalid == 0 and finite,
        f"niepoprawne lub brakujące: {invalid}; wszystkie skończone: {finite}",
    )
    return numeric


def _resolve_input_path(input_path: str) -> Path:
    path = Path(input_path)
    return path if path.is_absolute() else PROJECT_ROOT / path


def _manifest_snapshot_path(
    manifest: dict[str, object], snapshot_path: Path | None
) -> Path | None:
    if snapshot_path is not None:
        return snapshot_path
    source = manifest.get("source_file")
    if isinstance(source, str):
        candidate = _resolve_input_path(source)
        if candidate.is_file():
            return candidate
    snapshot_date = manifest.get("snapshot_date")
    if isinstance(snapshot_date, str):
        candidate = PROJECT_ROOT / "data" / f"full-{snapshot_date}.csv"
        if candidate.is_file():
            return candidate
    return None


def validate_manifest_payload(
    manifest: object,
    *,
    snapshot_path: Path | None = None,
) -> ValidationReport:
    report = ValidationReport("manifest")
    if not isinstance(manifest, dict):
        report.check("Typ dokumentu", False, "manifest musi być obiektem JSON")
        return report
    report.check("Typ dokumentu", True, "obiekt JSON")

    missing = sorted(MANIFEST_REQUIRED_FIELDS - set(manifest))
    report.check(
        "Wymagane pola",
        not missing,
        "wszystkie obecne" if not missing else f"brak: {', '.join(missing)}",
    )
    if missing:
        return report

    string_fields = ("model_version", "data_version", "method", "interval_method")
    bad_strings = [
        field_name
        for field_name in string_fields
        if not isinstance(manifest[field_name], str) or not str(manifest[field_name]).strip()
    ]
    report.check(
        "Identyfikatory i metoda",
        not bad_strings,
        "niepuste napisy" if not bad_strings else f"puste lub niepoprawne: {', '.join(bad_strings)}",
    )

    report.check(
        "target_transform",
        manifest["target_transform"] == "log1p",
        f"oczekiwane log1p, jest {manifest['target_transform']!r}",
    )
    report.check(
        "scope",
        manifest["scope"] == "Używane",
        f"oczekiwane Używane, jest {manifest['scope']!r}",
    )

    features = manifest["features"]
    features_ok = (
        isinstance(features, list)
        and all(isinstance(feature, str) for feature in features)
        and features == MODEL_FEATURES
    )
    report.check(
        "features",
        features_ok,
        "dokładna kolejność MODEL_FEATURES" if features_ok else "lista lub kolejność niezgodna z MODEL_FEATURES",
    )

    coverage = manifest["interval_coverage"]
    coverage_ok = _is_number(coverage) and 0 < float(coverage) < 1
    report.check(
        "interval_coverage",
        coverage_ok,
        "w przedziale (0, 1)" if coverage_ok else f"niepoprawne: {coverage!r}",
    )

    optional_strings = ("schema_version", "source_file", "code_commit")
    bad_optional = [
        field_name
        for field_name in optional_strings
        if field_name in manifest
        and (not isinstance(manifest[field_name], str) or not manifest[field_name].strip())
    ]
    report.check(
        "Pola opcjonalne tekstowe",
        not bad_optional,
        "poprawne" if not bad_optional else f"niepoprawne: {', '.join(bad_optional)}",
    )

    if "trained_at" in manifest:
        report.check(
            "trained_at",
            _is_valid_datetime(manifest["trained_at"]),
            f"ISO 8601 UTC: {manifest['trained_at']!r}",
        )
    if "snapshot_date" in manifest:
        report.check(
            "snapshot_date",
            _is_valid_date(manifest["snapshot_date"]),
            f"data kalendarzowa: {manifest['snapshot_date']!r}",
        )

    for field_name in ("training_rows", "calibration_rows", "test_rows", "row_count", "column_count"):
        if field_name in manifest:
            value = manifest[field_name]
            report.check(
                field_name,
                _is_integer(value) and int(value) > 0,
                f"dodatnia liczba całkowita: {value!r}",
            )

    if "input_sha256" in manifest:
        report.check(
            "input_sha256",
            _is_sha256(manifest["input_sha256"]),
            f"64 znaki hex: {manifest['input_sha256']!r}",
        )

    for metrics_name in ("metrics", "interval_metrics"):
        if metrics_name not in manifest:
            continue
        metrics = manifest[metrics_name]
        metrics_ok = isinstance(metrics, dict) and all(
            _is_number(value) for value in metrics.values()
        )
        report.check(
            metrics_name,
            metrics_ok,
            "wszystkie wartości skończone" if metrics_ok else "metriki muszą być skończonymi liczbami",
        )

    snapshot = _manifest_snapshot_path(manifest, snapshot_path)
    if snapshot is None:
        report.check(
            "Zgodność data_version z migawką",
            True,
            "brak pliku migawki; sprawdzono tylko format i snapshot_date",
        )
    else:
        expected = infer_data_version(snapshot)
        data_version = manifest.get("data_version")
        report.check(
            "Zgodność data_version z migawką",
            data_version == expected,
            f"manifest={data_version!r}, migawka={expected!r} ({snapshot})",
        )
        snapshot_date = manifest.get("snapshot_date")
        match = re.search(r"(\d{4}-\d{2}-\d{2})", expected)
        if snapshot_date is not None and match:
            report.check(
                "Zgodność snapshot_date z data_version",
                snapshot_date == match.group(1),
                f"manifest={snapshot_date!r}, data_version={match.group(1)!r}",
            )

        source = manifest.get("source_file")
        if isinstance(source, str):
            source_path = _resolve_input_path(source)
            if source_path.is_file() and isinstance(manifest.get("input_sha256"), str):
                actual_sha = sha256_file(source_path)
                report.check(
                    "SHA256 pliku treningowego",
                    actual_sha == manifest["input_sha256"],
                    f"{actual_sha} vs {manifest['input_sha256']}",
                )

    return report


def validate_manifest_file(path: Path, *, snapshot_path: Path | None = None) -> ValidationReport:
    report = ValidationReport(f"manifest: {path}")
    if not path.is_file():
        report.check("Plik manifestu", False, f"nie znaleziono {path}")
        return report
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except Exception as error:
        report.check("Wczytanie JSON", False, str(error))
        return report
    report.check("Wczytanie JSON", True, str(path))
    report.extend(validate_manifest_payload(manifest, snapshot_path=snapshot_path))
    return report


def validate_results_directory(directory: Path) -> ValidationReport:
    report = ValidationReport(f"wyniki: {directory}")
    comparison_path = directory / "comparison.csv"
    observations_path = directory / "observations.csv"
    missing = [str(path) for path in (comparison_path, observations_path) if not path.is_file()]
    if missing:
        report.check("Pliki wynikowe", False, f"brak: {', '.join(missing)}")
        return report
    try:
        comparison = pd.read_csv(comparison_path, encoding="utf-8-sig", low_memory=False)
        observations = pd.read_csv(observations_path, encoding="utf-8-sig", low_memory=False)
    except Exception as error:
        report.check("Wczytanie CSV", False, str(error))
        return report
    report.check(
        "Wczytanie CSV",
        True,
        f"comparison.csv ({len(comparison)} wierszy), observations.csv ({len(observations)} wierszy)",
    )

    comparison_columns = _columns_ok(list(comparison.columns), COMPARISON_COLUMNS)
    observations_columns = _columns_ok(list(observations.columns), OBSERVATION_COLUMNS)
    report.check("Kolumny comparison.csv", comparison_columns[0], comparison_columns[1])
    report.check("Kolumny observations.csv", observations_columns[0], observations_columns[1])
    if not comparison_columns[0] or not observations_columns[0]:
        return report

    report.check(
        "Braki w comparison.csv",
        not comparison.isna().any().any(),
        f"braki: {int(comparison.isna().sum().sum())}",
    )
    report.check(
        "Braki w observations.csv",
        not observations.isna().any().any(),
        f"braki: {int(observations.isna().sum().sum())}",
    )

    comparison_numeric = _numeric_frame(
        comparison,
        ["test_size", "seed", "n_train", "n_test", "mae_pln", "rmse_pln", "r2", "mape_pct"],
        report,
        "comparison",
    )
    observation_numeric = _numeric_frame(
        observations,
        [
            "row_index",
            "id",
            "year",
            "mileage_km",
            "price_pln",
            "baseline_pred_pln",
            "model_pred_pln",
            "baseline_abs_error_pln",
            "model_abs_error_pln",
            "baseline_ape_pct",
            "model_ape_pct",
        ],
        report,
        "observations",
    )

    if comparison_numeric is not None:
        test_size_ok = bool(
            ((comparison_numeric["test_size"] > 0) & (comparison_numeric["test_size"] < 1)).all()
        )
        seed_ok = bool(
            ((comparison_numeric["seed"] >= 0) & (comparison_numeric["seed"] % 1 == 0)).all()
        )
        counts_ok = bool(
            (comparison_numeric[["n_train", "n_test"]] > 0).all().all()
            and (comparison_numeric[["n_train", "n_test"]] % 1 == 0).all().all()
        )
        signs_ok = bool(
            (comparison_numeric[["mae_pln", "rmse_pln", "mape_pct"]] >= 0).all().all()
        )
        report.check(
            "Zakresy comparison.csv",
            test_size_ok and seed_ok and counts_ok and signs_ok,
            f"test_size={test_size_ok}, seed={seed_ok}, n>0={counts_ok}, metryki>=0={signs_ok}",
        )
        report.check(
            "Unikalność (split, method)",
            not comparison.duplicated(["split", "method"]).any(),
            f"duplikaty: {int(comparison.duplicated(['split', 'method']).sum())}",
        )
        method_values = set(comparison["method"].astype(str))
        report.check(
            "Dozwolone metody",
            method_values == {"baseline", "ridge"},
            f"metody: {sorted(method_values)}",
        )
        per_split = comparison.groupby("split")["method"].apply(lambda values: set(values))
        both_methods = all(methods == {"baseline", "ridge"} for methods in per_split)
        report.check(
            "Komplet metod w każdym podziale",
            both_methods,
            "baseline i ridge w każdym split" if both_methods else "brakuje metody w podziale",
        )

    if observation_numeric is not None:
        positive_ok = bool(
            (observation_numeric[["price_pln", "baseline_pred_pln", "model_pred_pln"]] > 0)
            .all()
            .all()
        )
        nonnegative_ok = bool(
            (
                observation_numeric[
                    [
                        "baseline_abs_error_pln",
                        "model_abs_error_pln",
                        "baseline_ape_pct",
                        "model_ape_pct",
                    ]
                ]
                >= 0
            )
            .all()
            .all()
        )
        row_index_ok = bool(
            (observation_numeric["row_index"] % 1 == 0).all()
            and (observation_numeric["id"] % 1 == 0).all()
        )
        report.check(
            "Znaki i jednostki observations.csv",
            positive_ok and nonnegative_ok and row_index_ok,
            f"ceny i prognozy>0={positive_ok}, błędy>=0={nonnegative_ok}, indeksy całkowite={row_index_ok}",
        )
        report.check(
            "Unikalność (split, row_index)",
            not observations.duplicated(["split", "row_index"]).any(),
            f"duplikaty: {int(observations.duplicated(['split', 'row_index']).sum())}",
        )
        report.check(
            "Unikalność id w obrębie split",
            not observations.duplicated(["split", "id"]).any(),
            f"duplikaty: {int(observations.duplicated(['split', 'id']).sum())}",
        )

    if "split" in comparison.columns and "split" in observations.columns:
        comparison_splits = set(comparison["split"].astype(str))
        observation_splits = set(observations["split"].astype(str))
        report.check(
            "Spójność splitów",
            comparison_splits == observation_splits,
            f"comparison={sorted(comparison_splits)}, observations={sorted(observation_splits)}",
        )
        counts_ok = True
        details = []
        for split, group in observations.groupby("split"):
            expected = comparison.loc[comparison["split"] == split, "n_test"]
            if len(expected) == 0 or not (expected == len(group)).all():
                counts_ok = False
                details.append(f"{split}: n_test != observations")
        report.check(
            "n_test zgodne z liczbą obserwacji",
            counts_ok,
            "zgodne" if counts_ok else "; ".join(details),
        )

    return report


def validate_run_payload(
    run: object,
    directory: Path,
    *,
    known_run_ids: set[str] | None = None,
) -> ValidationReport:
    report = ValidationReport(f"run: {directory}")
    if not isinstance(run, dict):
        report.check("Typ dokumentu", False, "run.json musi być obiektem JSON")
        return report
    report.check("Typ dokumentu", True, "obiekt JSON")

    missing = sorted(RUN_REQUIRED_FIELDS - set(run))
    report.check(
        "Wymagane pola",
        not missing,
        "wszystkie obecne" if not missing else f"brak: {', '.join(missing)}",
    )
    if missing:
        return report

    run_id = run["run_id"]
    run_id_ok = isinstance(run_id, str) and bool(RUN_ID_PATTERN.fullmatch(run_id))
    report.check(
        "run_id",
        run_id_ok,
        f"format YYYYMMDDTHHMMSSZ-8hex: {run_id!r}",
    )
    if known_run_ids is not None and isinstance(run_id, str):
        duplicate = run_id in known_run_ids
        report.check("Unikalność run_id", not duplicate, "unikalny" if not duplicate else "duplikat")
        known_run_ids.add(run_id)

    string_fields = ("data_version", "method", "input_path", "code_commit")
    bad_strings = [
        field_name
        for field_name in string_fields
        if not isinstance(run[field_name], str) or not run[field_name].strip()
    ]
    report.check(
        "Identyfikatory",
        not bad_strings,
        "niepuste napisy" if not bad_strings else f"niepoprawne: {', '.join(bad_strings)}",
    )
    methods = run["methods"]
    methods_ok = (
        isinstance(methods, list)
        and bool(methods)
        and all(isinstance(method, str) and method.strip() for method in methods)
        and len(set(methods)) == len(methods)
    )
    report.check(
        "methods",
        methods_ok,
        "niepusta lista unikalnych napisów" if methods_ok else f"niepoprawne: {methods!r}",
    )

    report.check(
        "input_sha256",
        _is_sha256(run["input_sha256"]),
        f"64 znaki hex: {run['input_sha256']!r}",
    )
    test_size_ok = _is_number(run["test_size"]) and 0 < float(run["test_size"]) < 1
    report.check("test_size", test_size_ok, f"w (0,1): {run['test_size']!r}")
    report.check("seed", _is_integer(run["seed"]) and int(run["seed"]) >= 0, f"całkowite >=0: {run['seed']!r}")
    report.check("alpha", _is_number(run["alpha"]) and float(run["alpha"]) > 0, f">0: {run['alpha']!r}")
    report.check("created_at", _is_valid_datetime(run["created_at"]), f"ISO 8601 UTC: {run['created_at']!r}")
    report.check(
        "status",
        run["status"] in {"completed", "failed"},
        f"completed/failed: {run['status']!r}",
    )

    input_path = _resolve_input_path(run["input_path"])
    if input_path.is_file():
        actual_sha = sha256_file(input_path)
        report.check(
            "SHA256 pliku wejściowego",
            actual_sha == run["input_sha256"],
            f"{actual_sha} vs {run['input_sha256']}",
        )
    else:
        report.check(
            "SHA256 pliku wejściowego",
            True,
            f"pominięto, brak pliku {input_path}",
        )

    outputs = run["outputs"]
    outputs_ok = isinstance(outputs, dict) and bool(outputs) and all(
        isinstance(name, str) and isinstance(relative, str) and relative
        for name, relative in outputs.items()
    )
    report.check(
        "outputs",
        outputs_ok,
        f"{len(outputs)} plików" if outputs_ok else f"niepoprawne: {outputs!r}",
    )
    if outputs_ok:
        missing_outputs = [
            relative
            for relative in outputs.values()
            if not (directory / relative).is_file()
        ]
        report.check(
            "Pliki w outputs",
            not missing_outputs,
            "wszystkie istnieją" if not missing_outputs else f"brak: {', '.join(missing_outputs)}",
        )

    comparison_path = directory / str(outputs.get("comparison", ""))
    observations_path = directory / str(outputs.get("observations", ""))
    if comparison_path.is_file() and observations_path.is_file():
        report.extend(validate_results_directory(directory), prefix="")
    elif "comparison" in outputs or "observations" in outputs:
        report.check(
            "Walidacja CSV",
            False,
            "outputs wskazuje comparison/observations, ale plików nie można otworzyć",
        )

    return report


def validate_run_directory(
    directory: Path,
    *,
    known_run_ids: set[str] | None = None,
) -> ValidationReport:
    report = ValidationReport(f"run: {directory}")
    run_path = directory / "run.json"
    if not run_path.is_file():
        report.check("Plik run.json", False, f"nie znaleziono {run_path}")
        return report
    try:
        payload = json.loads(run_path.read_text(encoding="utf-8"))
    except Exception as error:
        report.check("Wczytanie JSON", False, str(error))
        return report
    report.check("Wczytanie JSON", True, str(run_path))
    report.extend(validate_run_payload(payload, directory, known_run_ids=known_run_ids))
    return report


def validate_processed_file(path: Path) -> ValidationReport:
    report = ValidationReport(f"processed: {path}")
    if not path.is_file():
        report.check("Plik", False, f"nie znaleziono {path}")
        return report
    try:
        frame = pd.read_csv(path, encoding="utf-8-sig", low_memory=False)
    except Exception as error:
        report.check("Wczytanie CSV", False, str(error))
        return report
    report.check("Wczytanie CSV", True, f"{len(frame)} wierszy, {len(frame.columns)} kolumn")

    missing_columns = [column for column in PROCESSED_REQUIRED_COLUMNS if column not in frame.columns]
    report.check(
        "Wymagane kolumny",
        not missing_columns,
        "wszystkie obecne" if not missing_columns else f"brak: {', '.join(missing_columns)}",
    )
    if missing_columns:
        return report

    report.check(
        "Brak braków",
        not frame.isna().any().any(),
        f"braki: {int(frame.isna().sum().sum())}",
    )
    report.check(
        "Unikalność id",
        not frame["id"].duplicated().any() and frame["id"].notna().all(),
        f"duplikaty: {int(frame['id'].duplicated().sum())}",
    )

    numeric = frame[PROCESSED_NUMERIC_COLUMNS].apply(pd.to_numeric, errors="coerce")
    integer_ok = bool(
        numeric.notna().all().all()
        and (numeric % 1 == 0).all().all()
        and np.isfinite(numeric.to_numpy(dtype=float)).all()
    )
    report.check(
        "Typy liczbowe i całkowitość",
        integer_ok,
        "skończone liczby całkowite" if integer_ok else "niepoprawne lub niecałkowite wartości",
    )

    ranges_ok = True
    range_details = []
    for column, (minimum, maximum) in VALUE_RANGES.items():
        values = pd.to_numeric(frame[column], errors="coerce")
        outside = int(((values < minimum) | (values > maximum)).sum())
        if outside:
            ranges_ok = False
            range_details.append(f"{column}: {outside} poza {minimum:g}-{maximum:g}")
    report.check(
        "Zakresy wartości",
        ranges_ok,
        "wszystkie w zakresie" if ranges_ok else "; ".join(range_details),
    )

    dates = frame["created_at"].astype("string")
    matches = dates.str.match(DATE_PATTERN.pattern, na=False)
    parsed = pd.to_datetime(dates, errors="coerce", utc=True)
    invalid_dates = int((dates.notna() & (~matches | parsed.isna())).sum())
    report.check(
        "Format created_at",
        invalid_dates == 0,
        "ISO 8601 UTC" if invalid_dates == 0 else f"{invalid_dates} niepoprawnych dat",
    )

    flags = [
        column
        for column in frame.columns
        if column.startswith("has_") or column in BASE_FLAGS
    ]
    invalid_flags = 0
    for column in flags:
        values = pd.to_numeric(frame[column], errors="coerce")
        invalid_flags += int((frame[column].notna() & ~values.isin([0, 1])).sum())
    report.check(
        "Flagi 0/1",
        invalid_flags == 0,
        f"{len(flags)} kolumn flag poprawnych" if invalid_flags == 0 else f"{invalid_flags} niepoprawnych wartości",
    )

    categories_ok = True
    category_details = []
    for column, allowed in (
        ("new_used", ALLOWED_NEW_USED),
        ("gearbox", ALLOWED_GEARBOX),
    ):
        invalid = sorted(set(frame[column].dropna().astype(str)) - allowed)
        if invalid:
            categories_ok = False
            category_details.append(f"{column}: {', '.join(invalid)}")
    report.check(
        "Kategorie słownikowe",
        categories_ok,
        "zgodne ze słownikiem" if categories_ok else "; ".join(category_details),
    )

    return report
