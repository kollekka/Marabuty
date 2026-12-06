# Walidacja manifestu i plików wynikowych

## Cel

`scripts/validate_files.py` sprawdza reguły, których nie da się wymusić w
CSV/JSON: wymagane pola, typy, zakresy, daty, skończoność liczb, klucze,
kolejność cech i SHA256. Błędny plik kończy się komunikatem `FAIL` i kodem
wyjścia różnym od zera.

Walidacja dotyczy **artefaktów opublikowanych**: manifestu modelu,
`run.json`, `comparison.csv`, `observations.csv` i `sample-clean.csv`.
Nie zastępuje walidatora danych treningowych z #7; ten drugi ma odrzucać
`Nowość` i niepoprawne wiersze przed treningiem.

## Uruchomienie

```powershell
python scripts/validate_files.py --all
python scripts/validate_files.py --manifest models/manifest.json
python scripts/validate_files.py --run results/lab4
python scripts/validate_files.py --results results/lab4
python scripts/validate_files.py --processed data/processed/sample-clean.csv
```

`--all` (domyślnie, gdy nie podano celu) sprawdza:

- `models/manifest.json`,
- wszystkie `results/**/run.json`,
- katalogi `results/lab4/` i `results/lab4/sensitivity/` (jeśli nie zostały
  już sprawdzone jako run),
- `data/processed/sample-clean.csv`.

Opcjonalne `--snapshot data/full-2026-11-01.csv` wymusza porównanie
`data_version` manifestu z konkretną migawką. Bez tego pliku walidator
korzysta ze `source_file` albo `snapshot_date` z manifestu; jeśli plik nie
jest dostępny, sprawdza tylko format i spójność wewnętrzną.

Przykładowy wynik:

```text
PASS  features: dokładna kolejność MODEL_FEATURES
PASS  interval_coverage: w przedziale (0, 1)
FAIL  target_transform: oczekiwane log1p, jest 'raw'
Kontrole: 20 PASS, 1 FAIL
Wynik końcowy: FAIL
```

Kod wyjścia: `0` dla samego `PASS`, `1` przy co najmniej jednym `FAIL`.
Walidator wypisuje wszystkie kontrole, nie zatrzymuje się na pierwszym
błędzie.

## Manifest `models/manifest.json`

| Sprawdzenie | Reguła |
|---|---|
| Wymagane pola | `model_version`, `data_version`, `method`, `target_transform`, `features`, `scope`, `interval_method`, `interval_coverage` |
| Identyfikatory | `model_version`, `data_version`, `method`, `interval_method` to niepuste napisy |
| `target_transform` | dokładnie `log1p` |
| `scope` | dokładnie `Używane` |
| `features` | lista napisów dokładnie w kolejności `MODEL_FEATURES` z `app/features.py` |
| `interval_coverage` | skończona liczba w `(0, 1)`, bez `bool` |
| Pola opcjonalne | `schema_version`, `source_file`, `code_commit` jako niepuste napisy; `trained_at` i `snapshot_date` jako poprawne daty |
| Liczby wierszy | `training_rows`, `calibration_rows`, `test_rows`, `row_count`, `column_count` dodatnie i całkowite |
| SHA256 | `input_sha256` ma 64 znaki hex |
| Metryki | `metrics` i `interval_metrics`, jeśli obecne, zawierają wyłącznie skończone liczby |
| Zgodność z migawką | `data_version` = `otomoto-YYYY-MM-DD` wynikające z `source_file`/`--snapshot`; `snapshot_date` zgodne z datą w `data_version` |
| SHA256 wejścia | `input_sha256` ma poprawny format. Pełny przetworzony CSV bywa odtwarzany inną wersją pandas, więc automatyczne porównanie hasha pliku nie jest wymagane; jawne `--snapshot` służy do sprawdzenia wersji migawki. |

## `run.json`

| Sprawdzenie | Reguła |
|---|---|
| Wymagane pola | `run_id`, `data_version`, `method`, `methods`, `input_path`, `input_sha256`, `test_size`, `seed`, `alpha`, `code_commit`, `created_at`, `outputs`, `status` |
| `run_id` | format `YYYYMMDDTHHMMSSZ-8hex`; unikalny wśród sprawdzanych runów |
| `methods` | niepusta lista unikalnych, niepustych napisów |
| `input_sha256` | 64 znaki hex; jeśli `input_path` istnieje, hash pliku musi się zgadzać |
| `test_size` | skończona liczba w `(0, 1)` |
| `seed` | liczba całkowita `>= 0` |
| `alpha` | skończona liczba `> 0` |
| `created_at` | data i czas ISO 8601 UTC |
| `status` | `completed` albo `failed` |
| `outputs` | niepusty obiekt nazwa → ścieżka; każdy wskazany plik istnieje |
| CSV | jeśli `outputs` wskazuje `comparison.csv` i `observations.csv`, przechodzą one kontrole wyników |

`run.json` jest źródłem świeżości wyników: zawiera `data_version`,
`created_at` i SHA256 wejścia. Ten sam plik jest wskazany w
[`docs/diagrams/dataflow.mmd`](diagrams/dataflow.mmd).

## `comparison.csv` i `observations.csv`

| Plik | Sprawdzenia |
|---|---|
| `comparison.csv` | dokładne kolumny `split`, `test_size`, `seed`, `method`, `n_train`, `n_test`, `mae_pln`, `rmse_pln`, `r2`, `mape_pct`; brak braków; typy liczbowe i skończone wartości; `test_size` w `(0,1)`; `seed` całkowite `>=0`; `n_train`/`n_test` dodatnie i całkowite; `mae_pln`, `rmse_pln`, `mape_pct` `>=0`; `r2` skończone; unikalność `(split, method)`; metody `baseline` i `ridge` w każdym podziale |
| `observations.csv` | dokładne kolumny `split`, `row_index`, `id`, `make`, `model`, `year`, `mileage_km`, `price_pln`, `baseline_pred_pln`, `model_pred_pln`, `baseline_abs_error_pln`, `model_abs_error_pln`, `baseline_ape_pct`, `model_ape_pct`; brak braków; wartości skończone; ceny i prognozy `>0`; błędy i APE `>=0`; `row_index` i `id` całkowite; unikalność `(split, row_index)` i `(split, id)`; zgodność splitów i `n_test` z `comparison.csv` |

Jednostki wynikają z nazw kolumn: `_pln` to PLN, `_pct` to procenty.
Walidator nie przelicza jednostek; sprawdza znaki, skończoność i zgodność
typów. Arytmetykę metryk nadal sprawdza `scripts/check_results.py`; oba
skrypty można uruchomić razem.

## `sample-clean.csv`

| Sprawdzenie | Reguła |
|---|---|
| Wymagane kolumny | `id`, `created_at`, cechy z `MODEL_FEATURES`, `price_pln`, `new_used`, `fuel_type`, `gearbox`, `transmission`, `body_type`, `city`, `region` |
| `id` | niepuste i unikalne |
| Braki | brak braków w komórkach |
| Typy | kolumny liczbowe skończone i całkowite tam, gdzie mają sens |
| Zakresy | `price_pln` 1000–5 000 000, `mileage_km` 0–2 000 000, `year` 1950–2027, `engine_cc` 500–8000, `engine_power_km` 20–2000 |
| `created_at` | format `YYYY-MM-DDTHH:MM:SSZ` i poprawna data kalendarzowa |
| Flagi | wszystkie `has_*` oraz `damaged`, `registered_pl`, `first_owner`, `no_accident`, `service_aso`, `imported` mają wyłącznie `0`/`1` |
| Kategorie | `new_used` w `{Używane, Nowość}`; `gearbox` wyłącznie `Manualna` lub `Automatyczna` |

## Testy

`tests/test_validation.py` pokrywa co najmniej:

- poprawny manifest, `run.json`, wyniki Lab 4 i `sample-clean.csv`,
- błędny manifest: zła kolejność `features`, `interval_coverage = 1.0`,
  brak `scope`, `target_transform != log1p`,
- błędny CSV: duplikat `(split, row_index)`, `inf` w prognozie, duplikat
  `id` i flaga `2`,
- kod wyjścia CLI różny od zera i komunikat `FAIL` dla błędnego manifestu.

Uruchomienie:

```powershell
python -m pytest tests/test_validation.py
```

## Rozstrzygnięcie `gearbox`

Kontrakt API i słownik danych są spójne: `app/schemas.py` oraz
`scripts/quality_checks.py` dopuszczają wyłącznie `Manualna` i
`Automatyczna`. `Półautomatyczna` nie występuje w migawce, więc jest
odrzucana przez walidator żądania zamiast być udokumentowaną wartością
forward-compatible.
