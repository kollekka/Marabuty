# Prognozowanie cen używanych samochodów osobowych

Projekt zespołu **Marabuty**: model regresyjny i narzędzie do orientacyjnej wyceny samochodów używanych na polskim rynku ogłoszeń.

## Problem

Cena samochodu używanego zależy jednocześnie od wielu cech, a ogłoszenia podobnych aut różnią się na tyle mocno, że kupujący i sprzedający nie mają prostego punktu odniesienia. Projekt sprawdza, jak dokładnie można przewidzieć cenę ofertową na podstawie parametrów pojazdu i które cechy wpływają na nią najsilniej.

## Zespół

- Kacper Stopa
- Adrian Świeca
- Bartłomiej Taper

## Wersja prezentacyjna

Prezentowana wersja: tag [`v1.0.0`](https://github.com/kollekka/Marabuty/tree/v1.0.0).

## Dokumentacja

- [Raport końcowy](docs/report.md)
- [Gotowość wydania i wkład](docs/release-readiness.md)
- [Opis problemu](docs/problem.md)
- [Ocena źródła danych](docs/data.md)
- [Słownik danych](docs/data-dictionary.md)
- [Przedział niepewności prognozy (R2)](docs/interval.md)
- [Ranking ważności cech (R4)](docs/feature-importance.md)
- [Walidacja manifestu i wyników](docs/validation.md)
- [Architektura i UC-01](docs/architecture.md)
- [Model logiczny danych](docs/data-model.md)
- [Model fizyczny — schemat plików](docs/data-model-physical.md)
- [ADR-001: zapis wyników i artefaktu modelu](docs/decisions/001-storage.md)
- [Przegląd UC-01 (C5)](docs/reviews/uc-01.md)
- [Zadania Lab 5](docs/issues/data-model.md)
- [Testowanie i ocena rezultatów](docs/tests.md)
- [Scenariusz demonstracji](docs/presentation.md)
- [Wynik próby prezentacji](docs/rehearsal.md)
- [Slajdy (PPTX)](slides.pptx) i [eksport PDF](slides.pdf); źródło treści: [docs/slides.md](docs/slides.md)
- [Kontrola eksportu PDF](docs/pdf-checklist.md)
- [Odbiór wersji v1.0.0 (Issue #23)](docs/release-acceptance.md)
- [Przewodnik użytkownika](docs/user-guide.md)
- [Frontend React — uruchomienie](frontend/README.md)
- [ERD — kod Mermaid](docs/diagrams/data-model-erd.mmd)
- [Próbka danych (25 rekordów)](data/raw/sample.csv)

## Dane

Głównym źródłem są publiczne ogłoszenia z Otomoto.pl pozyskane własnym eksportem opartym na skrypcie [`MrKabas/Otomoto-Scraper`](https://github.com/MrKabas/Otomoto-Scraper) (MIT, autor: Kacper Stopa z zespołu Marabuty). Pełny eksport `data/full-2026-11-01.csv` zawiera 233 040 rekordów i 103 kolumny; `data/raw/sample.csv` to losowa próbka 25 rekordów (ziarno 42). Szczegóły, braki i ograniczenia opisuje [docs/data.md](docs/data.md).

## Środowisko i uruchomienie

Wymagany jest Python 3.9 lub nowszy (projekt testowano na 3.9.13). Zależności aplikacji i przetwarzania są zapisane w `requirements.txt`; zależności testowe w `requirements-dev.txt`.

```bash
python -m pip install -r requirements.txt
python scripts/prepare_data.py data/raw/sample.csv data/processed/sample-clean.csv
python scripts/quality_checks.py data/processed/sample-clean.csv
```

Na Windows, jeśli polecenie `python` nie jest dostępne w PATH, tych samych poleceń można użyć przez `py`.

Przetwarzanie próbki daje `data/processed/sample-clean.csv` z 25 rekordami i 81 kolumnami, bez braków w komórkach. Pełny eksport daje 228 318 rekordów i 81 kolumn. Kontrola jakości wypisuje `PASS` lub `FAIL` dla każdej kontroli i kończy się `Wynik: PASS` oraz kodem 0; dla próbki przechodzi 10 z 10 kontroli. Kod różny od zera oznacza naruszenie i wypisanie `FAIL`.

## Lab 4: uruchomienie porównania

Porównanie baseline (mediana ceny dla marki i modelu) z regresją Ridge opisuje [docs/experiment.md](docs/experiment.md). Skrypt to `scripts/compare_methods.py`.

### Środowisko `.venv`

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Linux i macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Katalog `.venv` nie trafia do repozytorium.

### Wyniki podstawowe (80/20)

```bash
python scripts/compare_methods.py data/processed/sample-clean.csv --data-version otomoto-2026-11-01-sample --test-size 0.2 --seed 42
```

### Próba wrażliwości (70/30)

```bash
python scripts/compare_methods.py data/processed/sample-clean.csv --data-version otomoto-2026-11-01-sample --test-size 0.3 --seed 42
```

Każdy run trafia do unikalnego katalogu `results/runs/<data_version>/<run_id>/` i zawiera `run.json` oraz `comparison.csv` i `observations.csv`. Ponowne uruchomienie tworzy nowy katalog, więc wyniki różnych runów nie nadpisują się. `run.json` zapisuje `data_version`, `created_at`, `input_sha256`, parametry i `status`; to z niego odbiorca odczytuje świeżość wyniku.

Zmienia się wyłącznie `--test-size`. Ziarno 42 i `alpha=1.0` pozostają bez zmian, a wyniki wrażliwości trafiają do osobnego katalogu i nie nadpisują wyników podstawowych.

Tryb zgodności `--output-dir <katalog>` zapisuje wynik w konkretnym katalogu. Taki katalog również dostaje `run.json`, a istniejące pliki nie są nadpisywane bez `--allow-overwrite`.

### Pliki wynikowe

| Plik | Zawartość |
|---|---|
| `results/runs/<data_version>/<run_id>/comparison.csv` | 2 wiersze — baseline i ridge; kolumny `split`, `test_size`, `seed`, `method`, `n_train`, `n_test`, `mae_pln`, `rmse_pln`, `r2`, `mape_pct` |
| `results/runs/<data_version>/<run_id>/observations.csv` | wiersze testowe — rzeczywista cena, prognozy obu metod, błędy bezwzględne i APE |
| `results/runs/<data_version>/<run_id>/run.json` | metadane runu: `run_id`, `data_version`, SHA256 wejścia, parametry, data i status |
| `results/lab4/` | historyczne wyniki Lab 4 dla 80/20; `run.json` dopisany retroaktywnie |
| `results/lab4/sensitivity/` | historyczne wyniki Lab 4 dla 70/30; również z `run.json` |

Skrypt sprawdza wejście (wymagane kolumny, brak braków, ceny dodatnie), blokuje nadpisanie pliku wejściowego i wypisuje wzory metryk wraz z ręcznym przykładem na trzech liczbach.

## API wyceny (Lab 5)

API znajduje się w `app/main.py` i udostępnia `POST /predict`. Uruchomienie lokalne:

```powershell
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Żądanie zawiera parametry samochodu używanego oraz `asking_price_pln`. API zwraca prognozę, przedział niepewności i ocenę ceny oferty. Zgodny artefakt jest w `models/price-ridge.joblib` (wersja `ridge-used-v1`, dane `otomoto-2026-11-01`), a manifest w `models/manifest.json`. Gdy plików brakuje lub są niezgodne, poprawne żądanie zwraca `503 model_not_ready` i nie podstawia ceny `0`.

Metodę kalibracji przedziału, pokrycie i wynik na pełnym zbiorze aut `Używane` opisuje [docs/interval.md](docs/interval.md).

Przykład żądania (PowerShell):

```powershell
$body = @{
  make = "Toyota"; model = "Corolla"; year = 2020; mileage_km = 65000
  engine_cc = 1798; engine_power_km = 122; fuel_type = "Hybryda"
  gearbox = "Automatyczna"; transmission = "Napęd na przednie koła"
  body_type = "Hatchback"; region = "Mazowieckie"; asking_price_pln = 64000
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/predict `
  -ContentType application/json -Body $body
```

Dla tej próbki artefakt zwraca prognozę ok. 70 727 PLN, przedział ok. 53 917–87 537 PLN i etykietę `around_estimate`. Wartości zależą od wersji artefaktu, więc testy sprawdzają kontrakt, a nie jedną zapamiętaną liczbę.

Testy:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

## Frontend React — formularz wyceny (#3)

Frontend znajduje się w `frontend/` i realizuje formularz UC-01: parametry
auta, cenę ofertową, walidację pól, prognozę, przedział i etykietę
`below_estimate` / `around_estimate` / `above_estimate`. Formularz podpowiada
marki, modele (na podstawie marki), paliwo, napęd, typ nadwozia i województwo.
Nie ma logowania ani historii wycen.

```powershell
cd frontend
npm install
npm run dev
```

Vite działa na `http://localhost:5173` i proxuje `POST /predict` do API na
`http://127.0.0.1:8000`, więc backend trzeba uruchomić w osobnym terminalu.
Inny adres API można ustawić przez `VITE_API_BASE_URL` (np. w `.env.local`);
API domyślnie dopuszcza CORS dla `http://localhost:5173` i
`http://127.0.0.1:5173` (lista w `CORS_ORIGINS`). Błędy 400, 422, 500 i 503
są pokazywane jako komunikaty, bez zastępczej ceny ani wartości `0`.

Testy i build:

```powershell
cd frontend
npm test
npm run build
```

## Eksport pojedynczej wyceny (CLI)

Ten sam przepływ UC-01 można uruchomić bez serwera HTTP i zapisać wynik do
pliku JSON. Wejście ma format żądania `POST /predict`, a wynik zawiera
parametry wejściowe, prognozę, przedział, jednostkę `PLN`, metodę oraz wersje
modelu i danych.

```powershell
python -m src.main --input data/test/forecast-request.json `
  --output results/lab6/forecast.json
```

Przykład oczekiwanego wyjścia (wartości mogą się różnić zależnie od wersji
artefaktu):

```text
INFO: Zapisano wynik: results/lab6/forecast.json
INFO: Prognoza: 70112.82 PLN, przedział: 53302.70-86922.94 PLN, ocena: around_estimate
```

Wynik w pliku ma postać:

```json
{
  "schema_version": "1.0",
  "generated_at": "2026-11-29T19:30:32Z",
  "input": {"make": "Toyota", "model": "Corolla", "asking_price_pln": 64000.0},
  "result": {
    "estimated_price_pln": 70112.82,
    "prediction_interval_pln": {"lower": 53302.70, "upper": 86922.94},
    "asking_price_pln": 64000.0,
    "comparison": "around_estimate",
    "currency": "PLN",
    "method": "ridge_log_linear",
    "model_version": "ridge-used-v1",
    "data_version": "otomoto-2026-11-01"
  }
}
```

Istniejącego pliku nie nadpisuje bez `--force`. Błędne dane wejściowe, brak
modelu lub błąd predykcji kończą się komunikatem i kodem różnym od zera, bez
tworzenia pliku wyniku.

## Testy automatyczne i pomiar czasu

Workflow `.github/workflows/check.yml` uruchamia testy na `push` i
`pull_request`, zapisuje raport JUnit i publikuje go jako artefakt GitHub
Actions.

```powershell
python -m pytest tests -v --junitxml=results/lab7/pytest.xml
```

Pomiar czasu pojedynczej wyceny przez CLI (minimum 5 powtórzeń po
rozgrzewce, kryterium mediany ≤ 2,0 s):

```powershell
python scripts/benchmark.py --repeats 5 --warmup 1 --criterion-seconds 2.0
```

Wyniki trafiają do `results/lab7/timing.csv`, a szczegóły pomiaru i statusy
wymagań opisuje [docs/tests.md](docs/tests.md).
## Lab 6: walidacja danych i trening artefaktu

Walidacja przetworzonego zbioru (A):

```powershell
python -m src.data_loader data/processed/sample-clean.csv
```

Poprawny plik kończy się `Wynik: PASS` i kodem 0. Brak pliku, brak kolumny, tekst zamiast liczby, `NaN`, wartość poza zakresem, duplikat `id` lub niepoprawna data kończą się kodem 1 i komunikatem z nazwą kolumny. Loader nie uzupełnia braków.

Walidator danych treningowych (#7) sprawdza dokładnie `MODEL_FEATURES` +
`price_pln`, braki, zakresy, skończoność, wyłącznie `new_used = Używane`
oraz daty. Jest wywoływany również wewnątrz `scripts/train_model.py` przed
treningiem; błąd zatrzymuje zapis artefaktu.

```powershell
python scripts/validate_training_data.py data/processed/full-2026-11-01.csv --filter-used
python scripts/validate_training_data.py data/processed/sample-clean.csv --strict-columns
```

Pełny przetworzony zbiór jest duży (228 318 rekordów, 81 kolumn, ok. 90 MB), więc pozostaje lokalnie i nie trafia do repozytorium. Odtworzenie i SHA256 opisuje [docs/processing.md](docs/processing.md). Trening artefaktu:

```powershell
python scripts/train_model.py data/processed/full-2026-11-01.csv `
  --output-dir models --coverage 0.8
```

Trening na pełnym zbiorze ograniczonym do `Używane` (203 698 rekordów) dał na teście: MAE 14 274,89 PLN, RMSE 38 889,94 PLN, R² 0,8426, MAPE 24,32% i pokrycie przedziału 0,802 przy nominalnym 0,8. Metryki są w `results/lab6/training-metrics.json`. Skrypt nie nadpisuje artefaktu bez `--force`, a brak modelu oznacza `503`, nie cenę `0`.

## Walidacja artefaktów

Manifest modelu, `run.json`, wyniki `comparison.csv`/`observations.csv` i `sample-clean.csv` sprawdza:

```powershell
python scripts/validate_files.py --all
```

Walidator kończy się kodem różnym od zera i komunikatem `FAIL`, jeśli brakuje pola, typ jest niepoprawny, liczba jest nieskończona, klucz się powtarza albo `data_version` nie zgadza się z migawką. Zasady i przykłady opisuje [docs/validation.md](docs/validation.md).

## Ważność cech (R4)

Ranking cech dla Ridge, lasu losowego i HistGradientBoosting opisuje [docs/feature-importance.md](docs/feature-importance.md). Analizę na pełnym zbiorze aut `Używane` uruchamia:

```powershell
python scripts/feature_importance.py data/processed/full-2026-11-01.csv `
    --data-version otomoto-2026-11-01 `
    --test-size 0.2 --seed 42
```

Wynik trafia do `results/feature-importance/<data_version>/<run_id>/` i zawiera ranking CSV, metryki modeli, wykres PNG oraz `run.json`.

## Lab 5: model danych i decyzja architektoniczna

- [Model logiczny](docs/data-model.md) opisuje obiekty, znaczenie pojedynczego rekordu i relacje. ERD jest **logiczny**, nie jest schematem bazy.
- [Model fizyczny](docs/data-model-physical.md) opisuje konkretny zapis plikowy: `data/`, `models/` i `results/runs/<data_version>/<run_id>/`; nie tworzymy fikcyjnej bazy.
- [ADR-001](docs/decisions/001-storage.md) uzasadnia wybór plików zamiast SQLite/PostgreSQL, podaje koszty i warunek ponownego rozważenia.
- [Przegląd UC-01](docs/reviews/uc-01.md) zawiera ustalenia F1–F10 i poprawki; zadania są w [indeksie Lab 5](docs/issues/data-model.md) oraz w GitHub Issues.
- Kod ERD do wklejenia w Mermaid Live Editor: [`docs/diagrams/data-model-erd.mmd`](docs/diagrams/data-model-erd.mmd).
