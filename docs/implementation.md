# Realizacja MVP (Lab 6)

Dokument zbiera kontrakt zespołu i wyniki realizacji. Sekcje 1 i 4 oraz podsekcję odtworzenia w sekcji 3 opracowała osoba A (dane, walidacja, konfiguracja). Sekcje 2–3 uzupełnia osoba C (interfejs, integracja), a sekcję 5 osoba B (metoda i ocena usprawnienia).

## 1. Zakres i powiązana dokumentacja

### Przepływ UC-01 i widoczny wynik

Realizowany jest jeden przepływ z [architektury](architecture.md): użytkownik wysyła parametry używanego auta i cenę ofertową do `POST /predict`, a API zwraca prognozę ceny w PLN, przedział niepewności i etykietę oceny ceny oferty (`below_estimate`, `around_estimate`, `above_estimate`). Widocznym wynikiem MVP jest odpowiedź JSON API, a nie zapis historii wyceny (patrz [ADR-001](decisions/001-storage.md)).

Powiązane dokumenty: [problem i wymagania](problem.md), [dane](data.md), [słownik danych](data-dictionary.md), [przetwarzanie](processing.md), [eksperyment](experiment.md), [model logiczny](data-model.md), [model fizyczny](data-model-physical.md).

### Moduły i pliki

| Osoba | Moduł | Pliki | Odpowiedzialność |
|---|---|---|---|
| A | dane i walidacja | `src/data_loader.py`, `scripts/prepare_data.py`, `scripts/quality_checks.py` | Wczytanie i walidacja przetworzonego CSV, przygotowanie danych, kontrole jakości, konfiguracja zależności. |
| B | metoda i ocena | `scripts/compare_methods.py`, `scripts/train_model.py`, `app/interval.py` | Ridge na `log1p(price_pln)`, kalibrator przedziału, metryki i trening artefaktu. |
| C | interfejs i integracja | `app/main.py`, `app/schemas.py`, `app/runtime.py`, `README.md` | `POST /predict`, walidacja żądania, mapowanie błędów, wczytanie artefaktu i dokumentacja uruchomienia. |

### Funkcje i sygnatury

| Funkcja | Sygnatura | Jednostki i uwagi |
|---|---|---|
| Wczytanie danych treningowych | `load_dataset(path: str \| Path, *, min_created_at=None, max_created_at=None, require_unique_id=True, require_ordered_dates=False) -> pandas.DataFrame` | Ceny w PLN, przebieg w km, pojemność w cm³, moc w KM. Brak imputacji w loaderze. |
| Walidacja ramki | `validate_dataset(df: pandas.DataFrame, *, min_created_at=None, max_created_at=None, require_unique_id=True, require_ordered_dates=False) -> pandas.DataFrame` | Zwraca tę samą ramkę; nie zmienia wartości. |
| Prognoza punktowa | `PredictionRuntime.predict(vehicle_features: dict[str, object]) -> RuntimePrediction` | `estimated_price_pln` w PLN; pipeline zwraca `log1p`, runtime odwraca przez `expm1`. |
| Przedział | `IntervalCalibrator.predict_interval(point_prediction_pln: float, feature_frame: pandas.DataFrame) -> tuple[float, float]` | Granice w PLN, dodatnie, zawierają prognozę punktową. |
| Wczytanie artefaktu | `PredictionRuntime.from_files(model_dir: Path) -> PredictionRuntime` | Weryfikuje `models/price-ridge.joblib` i `models/manifest.json`; brak zgodności oznacza `503`. |
| Aplikacja | `create_app(model_dir: Path \| None = None) -> FastAPI` | `MODEL_DIR` lub `models/`; runtime wczytywany przy pierwszym żądaniu. |

Kolejność cech jest częścią kontraktu i musi być równa `MODEL_FEATURES` z `app/runtime.py`: `year`, `mileage_km`, `engine_cc`, `engine_power_km`, `make`, `model`, `fuel_type`, `gearbox`, `transmission`, `body_type`, `new_used`, `region`.

### Sygnalizowanie błędów

- Loader: `DataValidationError` dziedziczy po `ValueError` i zawiera nazwę kolumny oraz liczbę problemów. Brak pliku, brak kolumny, tekst zamiast liczby, `NaN`, wartość ujemna lub poza zakresem, duplikat `id` i niepoprawna data przerywają walidację. Loader nie podstawia zera ani mediany.
- CLI walidacji danych: `python -m src.data_loader <plik>` kończy się `0` przy poprawnym pliku i `1` przy błędzie.
- API: `400 invalid_json`, `422 invalid_vehicle_input`, `503 model_not_ready`, `500 prediction_failed`. Żaden błąd nie jest zwracany jako cena `0`.
- Trening: brak wymaganej kolumny lub brak artefaktu przerywa skrypt kodem różnym od zera; wynik nie nadpisuje istniejącego pliku bez `--force`.

### Mała wspólna próbka i wynik oczekiwany

- Dane: `data/processed/sample-clean.csv` ma 25 rekordów i 81 kolumn; loader kończy walidację wynikiem `PASS`.
- API: żądanie `POST /predict` z `make="Toyota"`, `model="Corolla"`, `year=2020`, `mileage_km=65000`, `engine_cc=1798`, `engine_power_km=122`, `fuel_type="Hybryda"`, `gearbox="Automatyczna"`, `transmission="Napęd na przednie koła"`, `body_type="Hatchback"`, `region="Mazowieckie"`, `asking_price_pln=64000` zwraca HTTP 200. Dla artefaktu `ridge-used-v1` wynik to `estimated_price_pln ≈ 70 726,95 PLN`, przedział `53 916,84–87 537,07 PLN` i `comparison="around_estimate"`. Testy sprawdzają kontrakt (dodatnia prognoza, przedział zawiera prognozę, poprawna etykieta), a nie jedną zapamiętaną liczbę, bo wartości zależą od wersji artefaktu.

### Format wyniku i miejsce zapisu

Wynik główny to odpowiedź JSON API. Zawiera `estimated_price_pln` (PLN), `prediction_interval_pln.lower` i `.upper` (PLN), `asking_price_pln` (PLN), `comparison`, `currency="PLN"`, `method`, `model_version` i `data_version`. Artefakt modelu jest w `models/price-ridge.joblib`, a manifest w `models/manifest.json`. Wyniki treningu i ewaluacji trafiają do `results/lab6/`. Historia wycen nie jest zapisywana (ADR-001).

### Polecenie uruchomienia głównego przepływu

```powershell
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --port 8000
```

```powershell
$body = @{
  make = "Toyota"; model = "Corolla"; year = 2020; mileage_km = 65000
  engine_cc = 1798; engine_power_km = 122; fuel_type = "Hybryda"
  gearbox = "Automatyczna"; transmission = "Napęd na przednie koła"
  body_type = "Hatchback"; region = "Mazowieckie"; asking_price_pln = 64000
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/predict -ContentType application/json -Body $body
```

Kontrola danych treningowych:

```powershell
python -m src.data_loader data/processed/sample-clean.csv
```

### Zależności i konfiguracja

Zależności są w `requirements.txt`, a testowe w `requirements-dev.txt`. Zmienne środowiskowe są tylko nazwami w `.env.example`: `MODEL_DIR` (katalog artefaktu, domyślnie `models`). Plik `.env` i katalog `.venv` są ignorowane przez git.

### Gałęzie

- `feature/data-validation` — A: dane, walidacja, konfiguracja.
- `feature/method` — B: metoda, kalibrator i trening.
- `feature/interface` — C: interfejs, eksport i README.
- `feature/model-integration` — integracja artefaktu z `POST /predict` (#2).

## 2. Uruchomienie i integracja

[Do uzupełnienia przez osobę C — polecenie, wejście, wyjście, sprawdzona wersja, osoba weryfikująca.]

## 3. Podział prac i odtworzenie

[Do uzupełnienia przez osobę C — lista zadań z linkami do Issues/PR i rezultat każdej osoby.]

### 3.1. Odtworzenie według README (weryfikacja A)

Odtworzenie wykonano 2026-11-29 przez osobę A (nie autora integracji) w czystym katalogu `%TEMP%\baramuty-repro`, do którego skopiowano pliki repozytorium bez `.git`, `.venv`, `__pycache__`, `.pytest_cache` i bez dużych plików `full-2026-11-01.csv`. Użyto Pythona 3.13.5 i nowego środowiska `.venv`.

| Krok z README | Oczekiwany wynik | Otrzymany wynik |
|---|---|---|
| `python -m venv .venv` i `pip install -r requirements-dev.txt` | instalacja bez błędu | kod 0 |
| `python -m pytest` | wszystkie testy przechodzą | 32 passed, kod 0 |
| `python -m src.data_loader data/processed/sample-clean.csv` | `Wynik: PASS`, kod 0 | 25 rekordów, 81 kolumn, `PASS`, kod 0 |
| `python -m uvicorn app.main:app --port 8011` | start API | `Application startup complete` |
| `POST /predict` z próbką z sekcji 1 | HTTP 200, prognoza dodatnia, przedział, etykieta | `estimated_price_pln=70 726,95`, przedział `53 916,84–87 537,07`, `around_estimate` |

Brakujące lub niejasne kroki: README nie mówił wprost, że pełny plik do treningu jest lokalny i trzeba go najpierw odtworzyć; uzupełniono to w sekcji „Lab 6” README i w [przetwarzaniu](processing.md). Polecenie API zakłada domyślny katalog `models/`; alternatywę `MODEL_DIR` opisuje `.env.example`. Poza tym kroki z README wystarczyły do uruchomienia testów i API bez ręcznych poprawek.

## 4. Znane ograniczenia i otwarte zadania

- Pełny przetworzony zbiór `data/processed/full-2026-11-01.csv` (228 318 rekordów, 81 kolumn, ok. 90 MB) pozostaje lokalnie i nie trafia do repozytorium. Sposób odtworzenia, rozmiar i SHA256 `383ACA4D…9ED55` opisuje [przetwarzanie](processing.md). Artefakt `models/price-ridge.joblib` jest mały (ok. 25 kB) i jest wersjonowany. Zadań pilnuje [#6](https://github.com/kollekka/Marabuty/issues/6).
- Model jest trenowany na jednej migawce z 2026-11-01 i cenach ofertowych, a nie transakcyjnych. Wynik jest orientacyjny i nie pozwala prognozować zmian cen w czasie. Na teście pełnego zbioru MAE wynosi 14 274,89 PLN, RMSE 38 889,94 PLN, R² 0,8426, a MAPE 24,32%, więc próg ok. 15% z R6 nie jest spełniony.
- Przedział niepewności jest wstępnie kalibrowany na zbiorze kalibracyjnym (split conformal). Poziom pokrycia i metodę trzeba zweryfikować na pełnym zbiorze; zadanie [#4](https://github.com/kollekka/Marabuty/issues/4) pozostaje otwarte.
- Formularz React istnieje w `frontend/` i realizuje UC-01 (#3): walidację, wywołanie `POST /predict`, prognozę, przedział i ocenę oferty. Interfejs jest uruchamiany przez Vite i proxuje żądania do API.
- Ranking ważności cech dla trzech metod (R4) nie jest zaimplementowany; zadanie [#5](https://github.com/kollekka/Marabuty/issues/5).
- Walidacja schematu manifestu i plików wynikowych jest częścią runtime, ale pełny walidator z testami pozostaje w [#11](https://github.com/kollekka/Marabuty/issues/11).
- Walidator danych treningowych z filtrem `new_used = Używane` i kontrolą chronologii jest w [#7](https://github.com/kollekka/Marabuty/issues/7). Obecny `src/data_loader.py` sprawdza schemat, zakresy, typy, `id` i daty, a filtrowanie `Używane` wykonuje skrypt treningowy.
- Metadane świeżości (`generated_at`, `data_version`) w wynikach Lab 4 pozostają zadaniem [#8](https://github.com/kollekka/Marabuty/issues/8).
- `gearbox = Półautomatyczna` jest przyjmowane przez API jako wartość forward-compatible, ale nie występuje w migawce ani w słowniku jako zaobserwowana kategoria. Decyzję o ewentualnym usunięciu zostawia [#11](https://github.com/kollekka/Marabuty/issues/11).
- Ciągłość i kolejność dat nie są wymagane dla pojedynczego żądania UC-01. Loader może je sprawdzić opcjonalnie (`require_ordered_dates`, okno `min_created_at`/`max_created_at`).

## 5. Ocena usprawnienia implementacji

[Do uzupełnienia przez osobę B — fragment, zmiana przed/po albo uzasadnienie, próbka i potwierdzenie poprawności.]
