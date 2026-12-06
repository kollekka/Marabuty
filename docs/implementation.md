# Realizacja MVP (Lab 6)

Dokument zbiera kontrakt zespołu i wyniki realizacji. Sekcje 1 i 4 oraz podsekcję odtworzenia w sekcji 3 opracował `kollekka` (Adrian Świeca; dane, walidacja, konfiguracja). Sekcje 2–3 uzupełnił `Hjartlos` (Bartłomiej Taper; interfejs, integracja), a sekcję 5 `MrKabas` (Kacper Stopa; metoda i ocena usprawnienia).

## 1. Zakres i powiązana dokumentacja

### Przepływ UC-01 i widoczny wynik

Realizowany jest jeden przepływ z [architektury](architecture.md): użytkownik wysyła parametry używanego auta i cenę ofertową do `POST /predict`, a API zwraca prognozę ceny w PLN, przedział niepewności i etykietę oceny ceny oferty (`below_estimate`, `around_estimate`, `above_estimate`). Widocznym wynikiem MVP jest odpowiedź JSON API, a nie zapis historii wyceny (patrz [ADR-001](decisions/001-storage.md)).

Powiązane dokumenty: [problem i wymagania](problem.md), [dane](data.md), [słownik danych](data-dictionary.md), [przetwarzanie](processing.md), [eksperyment](experiment.md), [model logiczny](data-model.md), [model fizyczny](data-model-physical.md).

### Moduły i pliki

| Osoba | Moduł | Pliki | Odpowiedzialność |
|---|---|---|---|
| Adrian Świeca | dane i walidacja | `src/data_loader.py`, `scripts/prepare_data.py`, `scripts/quality_checks.py` | Wczytanie i walidacja przetworzonego CSV, przygotowanie danych, kontrole jakości, konfiguracja zależności. |
| Kacper Stopa | metoda i ocena | `scripts/compare_methods.py`, `scripts/train_model.py`, `src/production_model.py`, `src/method.py`, `app/interval.py` | LightGBM na `log1p(price_pln)`, model odniesienia Ridge, kalibrator przedziału, metryki i trening artefaktu. |
| Bartłomiej Taper | interfejs i integracja | `app/main.py`, `app/schemas.py`, `app/runtime.py`, `src/main.py`, `frontend/`, `README.md` | `POST /predict`, CLI eksportu, formularz React, walidacja żądania, mapowanie błędów, wczytanie artefaktu i dokumentacja uruchomienia. |

### Funkcje i sygnatury

| Funkcja | Sygnatura | Jednostki i uwagi |
|---|---|---|
| Wczytanie danych treningowych | `load_dataset(path: str \| Path, *, min_created_at=None, max_created_at=None, require_unique_id=True, require_ordered_dates=False) -> pandas.DataFrame` | Ceny w PLN, przebieg w km, pojemność w cm³, moc w KM. Brak imputacji w loaderze. |
| Walidacja ramki | `validate_dataset(df: pandas.DataFrame, *, min_created_at=None, max_created_at=None, require_unique_id=True, require_ordered_dates=False) -> pandas.DataFrame` | Zwraca tę samą ramkę; nie zmienia wartości. |
| Prognoza punktowa | `PredictionRuntime.predict(vehicle_features: dict[str, object]) -> RuntimePrediction` | `estimated_price_pln` w PLN; pipeline zwraca `log1p`, runtime odwraca przez `expm1`. |
| Przedział | `IntervalCalibrator.predict_interval(point_prediction_pln: float, feature_frame: pandas.DataFrame) -> tuple[float, float]` | Granice w PLN, dodatnie, zawierają prognozę punktową. |
| Wczytanie artefaktu | `PredictionRuntime.from_files(model_dir: Path) -> PredictionRuntime` | Weryfikuje `models/price-lightgbm.joblib` i `models/manifest.json`; brak zgodności oznacza `503`. |
| Aplikacja | `create_app(model_dir: Path \| None = None) -> FastAPI` | `MODEL_DIR` lub `models/`; runtime wczytywany przy pierwszym żądaniu. |
| Eksport CLI | `run(input_path: Path, output_path: Path, *, model_dir: Path, force: bool = False, runtime_factory=None) -> dict[str, object]` | Czyta JSON żądania, wywołuje runtime, zapisuje JSON z inputem, wynikiem, jednostką i wersjami; istniejący plik wymaga `--force`. |

Kolejność cech jest częścią kontraktu i musi być równa `MODEL_FEATURES` z `app/features.py`: `year`, `mileage_km`, `engine_cc`, `engine_power_km`, `damaged`, `registered_pl`, `first_owner`, `no_accident`, `service_aso`, `imported`, `make`, `model`, `fuel_type`, `gearbox`, `transmission`, `body_type`, `region`.

### Sygnalizowanie błędów

- Loader: `DataValidationError` dziedziczy po `ValueError` i zawiera nazwę kolumny oraz liczbę problemów. Brak pliku, brak kolumny, tekst zamiast liczby, `NaN`, wartość ujemna lub poza zakresem, duplikat `id` i niepoprawna data przerywają walidację. Loader nie podstawia zera ani mediany.
- CLI walidacji danych: `python -m src.data_loader <plik>` kończy się `0` przy poprawnym pliku i `1` przy błędzie.
- API: `400 invalid_json`, `422 invalid_vehicle_input`, `503 model_not_ready`, `500 prediction_failed`. Żaden błąd nie jest zwracany jako cena `0`.
- Trening: brak wymaganej kolumny lub brak artefaktu przerywa skrypt kodem różnym od zera; wynik nie nadpisuje istniejącego pliku bez `--force`.

### Mała wspólna próbka i wynik oczekiwany

- Dane: `data/processed/sample-clean.csv` ma 25 rekordów i 81 kolumn; loader kończy walidację wynikiem `PASS`.
- API: żądanie `POST /predict` z `make="Toyota"`, `model="Corolla"`, `year=2020`, `mileage_km=65000`, `engine_cc=1798`, `engine_power_km=122`, `fuel_type="Hybryda"`, `gearbox="Automatyczna"`, `transmission="Napęd na przednie koła"`, `body_type="Hatchback"`, `region="Mazowieckie"`, `asking_price_pln=64000` zwraca HTTP 200. Dla artefaktu `lgbm-used-v1` wynik to `estimated_price_pln ≈ 71 547,45 PLN`, przedział `61 257,85–83 565,38 PLN` i `comparison="around_estimate"`. Testy sprawdzają kontrakt (dodatnia prognoza, przedział zawiera prognozę, poprawna etykieta), a nie jedną zapamiętaną liczbę, bo wartości zależą od wersji artefaktu.

### Format wyniku i miejsce zapisu

Wynik główny to odpowiedź JSON API. Zawiera `estimated_price_pln` (PLN), `prediction_interval_pln.lower` i `.upper` (PLN), `asking_price_pln` (PLN), `comparison`, `currency="PLN"`, `method`, `model_version` i `data_version`. Artefakt modelu jest w `models/price-lightgbm.joblib`, a manifest w `models/manifest.json`. Wyniki treningu i ewaluacji trafiają do `results/production/`. Historia wycen nie jest zapisywana (ADR-001).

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

- `feature/data-validation` — Adrian Świeca: dane, walidacja, konfiguracja.
- `feature/method` — Kacper Stopa: metoda, kalibrator i trening.
- `feature/interface` — Bartłomiej Taper: interfejs, eksport i README.
- `feature/model-integration` — integracja artefaktu z `POST /predict` (#2).

## 2. Uruchomienie i integracja

### Główny przepływ

Główny interfejs to `POST /predict` w FastAPI oraz formularz React w
`frontend/`. Ten sam kontrakt wejścia obsługuje CLI `src/main.py`, który
zapisuje wynik do pliku JSON.

```powershell
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --port 8000
```

W drugim terminalu:

```powershell
cd frontend
npm install
npm run dev
```

CLI bez serwera HTTP:

```powershell
python -m src.main --input data/test/forecast-request.json `
  --output results/lab6/forecast.json
```

### Wejście

JSON z polami `make`, `model`, `year`, `mileage_km`, opcjonalnie
`engine_cc`, `engine_power_km`, `fuel_type`, `gearbox`, `transmission`,
`body_type`, `region`, oraz wymaganym `asking_price_pln`. Przykład:
`data/test/forecast-request.json`.

### Wyjście

- API: HTTP 200 i JSON z `estimated_price_pln`, `prediction_interval_pln`,
  `asking_price_pln`, `comparison`, `currency="PLN"`, `method`,
  `model_version`, `data_version`.
- CLI: plik JSON z `input`, `result` oraz `generated_at`; `result` ma ten sam
  kontrakt co odpowiedź API.
- Błąd: czytelny komunikat i kod wyjścia różny od zera; CLI nie tworzy pliku
  wyniku, a API nie zwraca ceny `0`.

### Weryfikacja

Sprawdzona wersja: commit `daafb0d`, po scaleniu `src/method.py`
i PR #17 (commit `a09d403`). Weryfikacja: Bartłomiej Taper.

| Sprawdzenie | Wynik |
|---|---|
| `python -m pytest -q` | 79 passed |
| `python -m src.main --input data/test/forecast-request.json --output <temp>` | kod 0, prognoza ok. 71 547,45 PLN, przedział ok. 61 257,85–83 565,38 PLN, `around_estimate` |
| `npm test` w `frontend/` | 10 passed |
| `npm run build` w `frontend/` | kod 0 |
| `POST /predict` dla próbki z sekcji 1 | HTTP 200, dodatnia prognoza i przedział |

## 3. Podział prac i odtworzenie

### 3.1. Zadania i rezultaty

| Osoba | Zakres | Issues / PR | Rezultat |
|---|---|---|---|
| Adrian Świeca | dane, walidacja, konfiguracja | [#6](https://github.com/kollekka/Marabuty/issues/6), [#9](https://github.com/kollekka/Marabuty/issues/9), [#13](https://github.com/kollekka/Marabuty/issues/13), [PR #14](https://github.com/kollekka/Marabuty/pull/14) | `src/data_loader.py`, `scripts/prepare_data.py`, `scripts/quality_checks.py`, `requirements.txt`, `.env.example`, `.gitignore`; sekcje 1 i 4 oraz odtworzenie 3.2 |
| Kacper Stopa | metoda, kalibrator, ocena | [#1](https://github.com/kollekka/Marabuty/issues/1), [#4](https://github.com/kollekka/Marabuty/issues/4), [#5](https://github.com/kollekka/Marabuty/issues/5), [#8](https://github.com/kollekka/Marabuty/issues/8), [#11](https://github.com/kollekka/Marabuty/issues/11), [PR #16](https://github.com/kollekka/Marabuty/pull/16) | `src/method.py`, `tests/test_method.py`, `scripts/train_model.py`, `app/interval.py`, `scripts/feature_importance.py`, `scripts/validate_files.py`; sekcja 5 |
| Bartłomiej Taper | interfejs, eksport, integracja, README | [#3](https://github.com/kollekka/Marabuty/issues/3), [#7](https://github.com/kollekka/Marabuty/issues/7), commit `f5a1967`, commit `daafb0d` | `app/main.py`, `app/schemas.py`, `app/runtime.py`, `src/main.py`, `tests/test_main.py`, `frontend/`, `scripts/validate_training_data.py`, `tests/test_training_validation.py`, README, sekcje 2–3 |

### 3.2. Odtworzenie według README (weryfikacja Adriana Świecy)

Odtworzenie wykonano 2026-11-29 przez Adriana Świecę (nie autora integracji) w czystym katalogu `%TEMP%\baramuty-repro`, do którego skopiowano pliki repozytorium bez `.git`, `.venv`, `__pycache__`, `.pytest_cache` i bez dużych plików `full-2026-11-01.csv`. Użyto Pythona 3.13.5 i nowego środowiska `.venv`.

| Krok z README | Oczekiwany wynik | Otrzymany wynik |
|---|---|---|
| `python -m venv .venv` i `pip install -r requirements-dev.txt` | instalacja bez błędu | kod 0 |
| `python -m pytest` | wszystkie testy przechodzą | 32 passed, kod 0 |
| `python -m src.data_loader data/processed/sample-clean.csv` | `Wynik: PASS`, kod 0 | 25 rekordów, 81 kolumn, `PASS`, kod 0 |
| `python -m uvicorn app.main:app --port 8011` | start API | `Application startup complete` |
| `POST /predict` z próbką z sekcji 1 | HTTP 200, prognoza dodatnia, przedział, etykieta | `estimated_price_pln=70 726,95`, przedział `53 916,84–87 537,07`, `around_estimate` |

Brakujące lub niejasne kroki: README nie mówił wprost, że pełny plik do treningu jest lokalny i trzeba go najpierw odtworzyć; uzupełniono to w sekcji „Lab 6” README i w [przetwarzaniu](processing.md). Polecenie API zakłada domyślny katalog `models/`; alternatywę `MODEL_DIR` opisuje `.env.example`. Poza tym kroki z README wystarczyły do uruchomienia testów i API bez ręcznych poprawek.

### 3.3. Przegląd PR od Kacpra Stopy

Sprawdzono moduł `src/method.py` i testy `tests/test_method.py` z commita
`b2396be` ([PR #16](https://github.com/kollekka/Marabuty/pull/16)):

- **Zgodność z kontraktem:** `forecast(history, vehicle) -> float` przyjmuje
  historię bez bieżącego wiersza i zwraca cenę w PLN; test ręcznego wyniku
  Lab 4 oczekuje `10 932,13 PLN`, a nie wartości wyliczonej z implementacji.
- **Obsługa błędów:** brak historii, zbyt krótka historia, puste wejście,
  tekst zamiast liczby, wartość ujemna i niepoprawne cechy kończą się
  `ValueError`; nie ma zastępczego zera.
- **Wyciek informacji:** `price_pln` z `vehicle` jest ignorowany, a pipeline
  dopasowuje się wyłącznie na `history`; test `test_forecast_does_not_use_target_from_vehicle`
  potwierdza brak wpływu ceny z pojazdu.
- **Higiena zmiany:** brak sekretów, plików tymczasowych i nowych zależności
  poza już zadeklarowanymi; testy przechodzą.
- **Uwaga niewymagająca blokady:** `forecast` trenuje pipeline przy każdym
  wywołaniu. Dla pojedynczej wyceny w MVP jest to poprawne i zgodne z zakresem,
  ale droższe niż użycie gotowego artefaktu z `models/`; ewentualna
  optymalizacja nie zmienia kryteriów odbioru.

Wniosek: PR spełnia kryteria odbioru; brak uwag krytycznych.

## 4. Znane ograniczenia i otwarte zadania

- Pełny przetworzony zbiór `data/processed/full-2026-11-01.csv` (228 318 rekordów, 81 kolumn, ok. 90 MB) pozostaje lokalnie i nie trafia do repozytorium. Sposób odtworzenia, rozmiar i SHA256 `383ACA4D…9ED55` opisuje [przetwarzanie](processing.md). Artefakt `models/price-lightgbm.joblib` ma ok. 6,6 MB i jest wersjonowany. Zadań pilnuje [#6](https://github.com/kollekka/Marabuty/issues/6).
- Model jest trenowany na jednej migawce z 2026-11-01 i cenach ofertowych, a nie transakcyjnych. Wynik jest orientacyjny i nie pozwala prognozować zmian cen w czasie. Na teście pełnego zbioru MAE wynosi 8 857,86 PLN, RMSE 26 909,78 PLN, R² 0,9246, a MAPE 14,66%, więc próg ok. 15% z R6 jest spełniony.
- Przedział niepewności jest wstępnie kalibrowany na zbiorze kalibracyjnym (split conformal). Poziom pokrycia i metodę trzeba zweryfikować na pełnym zbiorze; zadanie [#4](https://github.com/kollekka/Marabuty/issues/4) pozostaje otwarte.
- Formularz React istnieje w `frontend/` i realizuje UC-01 (#3): walidację, wywołanie `POST /predict`, prognozę, przedział i ocenę oferty. Interfejs jest uruchamiany przez Vite i proxuje żądania do API.
- Ranking ważności cech dla trzech metod (R4) jest zaimplementowany w `scripts/feature_importance.py`; wyniki i wykres opisuje [raport ważności cech](feature-importance.md), a pliki są w `results/feature-importance/`.
- Walidacja schematu manifestu i plików wynikowych jest częścią runtime, ale pełny walidator z testami pozostaje w [#11](https://github.com/kollekka/Marabuty/issues/11).
- Walidator danych treningowych z filtrem `new_used = Używane` i kontrolą chronologii jest w [#7](https://github.com/kollekka/Marabuty/issues/7). Obecny `src/data_loader.py` sprawdza schemat, zakresy, typy, `id` i daty, a filtrowanie `Używane` wykonuje skrypt treningowy.
- Metadane świeżości (`generated_at`, `data_version`) w wynikach Lab 4 pozostają zadaniem [#8](https://github.com/kollekka/Marabuty/issues/8).
- `gearbox = Półautomatyczna` jest dopuszczone przez loader danych treningowych, ale API odrzuca tę wartość (`app/schemas.py`), bo nie występuje w migawce ani w słowniku jako zaobserwowana kategoria. Decyzję o ewentualnym usunięciu z loadera zostawia [#11](https://github.com/kollekka/Marabuty/issues/11).
- Ciągłość i kolejność dat nie są wymagane dla pojedynczego żądania UC-01. Loader może je sprawdzić opcjonalnie (`require_ordered_dates`, okno `min_created_at`/`max_created_at`).

## 5. Ocena usprawnienia implementacji

**Autor:** `MrKabas` (metoda i ocena).

### Sprawdzony fragment i powód wyboru

Fragment: `prepare_history` w `src/method.py` — walidacja historii i budowa ramki wejściowej dla pipeline'u. Wybrałem go, bo jest wykonywany przed każdym `forecast`, a w wersji początkowej te same kolumny były przetwarzane dwa razy: raz na potrzeby kontroli danych, drugi raz przy budowie ramki dla modelu. Było to powielone obliczenie: pięć kolumn liczbowych przechodziło `pd.to_numeric`, a osiem kolumn kategorycznych `astype("string").str.strip()` w obu etapach. Fragment nie zawiera dopasowania Ridge, więc jego czas można zmierzyć osobno i nie jest ukryty za kosztem uczenia.

### Zmiana i porównanie przed/po

Zmiana: podczas walidacji zapisuję już przeliczone serie liczbowe (`numeric_values`) i znormalizowane kategorie (`categorical_values`), a następnie używam ich do zbudowania ramki `clean`. Nie zmieniam reguł walidacji, nie usuwam żadnego sprawdzenia i nie zmieniam kolejności cech ani hiperparametrów. Dzięki temu każda kolumna jest konwertowana lub normalizowana tylko raz.

Pomiar: pierwsze 20 000 wierszy `data/processed/full-2026-11-01.csv` (81 kolumn), 7 pomiarów po rozgrzewce, ten sam proces i maszyna; Python 3.10.6, pandas 2.3.3, numpy 2.2.6, scikit-learn 1.7.2. Czas dotyczy wyłącznie `prepare_history`, nie całego `forecast`.

| Wersja | min [ms] | mediana [ms] | średnia [ms] | max [ms] | Odcisk ramki |
|---|---:|---:|---:|---:|---:|
| przed | 48,38 | 49,25 | 49,28 | 50,58 | 12 864 515 683 809 338 685 |
| po | 27,56 | 28,86 | 30,05 | 38,38 | 12 864 515 683 809 338 685 |
| różnica | −20,82 | −20,39 | −19,23 | −12,20 | bez zmian |

Mediana spadła z 49,25 ms do 28,86 ms, czyli o 20,39 ms (−41,4%; około 1,71× szybciej). Pojedyncze pomiary wahają się, dlatego podaję min/medianę/średnią/max, a nie tylko najlepszy wynik.

### Próbka, warunki i potwierdzenie poprawności

- Próbka: pierwsze 20 000 wierszy pełnego przetworzonego zbioru; plik pozostaje lokalny i jest ignorowany przez git, zgodnie z `docs/processing.md`. Ten sam plik i ta sama liczba wierszy były użyte przed i po zmianie.
- Odcisk `pd.util.hash_pandas_object(prepared, index=True).sum()` jest identyczny przed i po: `12864515683809338685`. Oznacza to, że przygotowana ramka ma te same wartości i ten sam układ wierszy.
- `python -m pytest tests/test_method.py -q` → 9 passed; wynik dla `row_index=8` nadal wynosi 10 932,13 PLN, zgodnie z ręcznym rachunkiem z `docs/experiment.md`.
- `python -m pytest -q` → 73 passed. Testy błędów (pusta i za krótka historia, puste wejście, tekst i cena niedodatnia, niepoprawne pole pojazdu) nadal przechodzą, więc kontrola danych nie została osłabiona.
- Odtworzenie pomiaru: `python scripts/benchmark_method.py data/processed/full-2026-11-01.csv --rows 20000 --repeats 7`.

Ograniczenie: pomiar dotyczy jednej maszyny i jednej próbki; nie jest benchmarkiem całego API ani gwarancją takiego samego zysku na innym sprzęcie. Nie zmieniano metody Ridge ani wyniku modelu — zmiana dotyczy tylko sposobu przygotowania tej samej ramki wejściowej.
