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
- [Model produkcyjny](docs/model.md)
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

Wymagany jest Python 3.9 lub nowszy. Zależności aplikacji i przetwarzania są zapisane w `requirements.txt`; zależności testowe w `requirements-dev.txt`.

```bash
python -m pip install -r requirements.txt
python scripts/prepare_data.py data/raw/sample.csv data/processed/sample-clean.csv
python scripts/quality_checks.py data/processed/sample-clean.csv
```

Na Windows, jeśli polecenie `python` nie jest dostępne w PATH, tych samych poleceń można użyć przez `py`.

Przetwarzanie próbki daje `data/processed/sample-clean.csv` z 25 rekordami i 81 kolumnami. Pełny eksport daje 228 318 rekordów i 81 kolumn. Kontrola jakości wypisuje `PASS` lub `FAIL` dla każdej kontroli i kończy się `Wynik: PASS` oraz kodem 0; dla próbki przechodzi 10 z 10 kontroli. Kod różny od zera oznacza naruszenie i wypisanie `FAIL`.

## Model produkcyjny

Modelem produkcyjnym jest **LightGBM** uczony na `log1p(price_pln)` dla aut `Używane`. Model korzysta z 17 cech: czterech parametrów technicznych, sześciu flag stanu i historii oraz siedmiu cech kategorycznych.

| Metryka | Wartość |
|---|---:|
| MAE | 8 857,86 PLN |
| RMSE | 26 909,78 PLN |
| R² | 0,9246 |
| MAPE | 14,66% |
| pokrycie przedziału (nominalne 0,80) | 0,806 |
| mediana szerokości przedziału | 17 686,08 PLN |

Wynik pochodzi z podziału 70% trening / 15% kalibracja / 15% test (ziarno 42) na pełnym zbiorze aut `Używane` (203 698 rekordów). Model jest trenowany na 142 588 rekordach, kalibrowany na 30 555 i testowany na 30 555. Metryki zapisuje `results/production/training-metrics.json`.

### Cechy modelu

Liczbowe (10):

`year`, `mileage_km`, `engine_cc`, `engine_power_km`, `damaged`, `registered_pl`, `first_owner`, `no_accident`, `service_aso`, `imported`.

Kategoryczne (7):

`make`, `model`, `fuel_type`, `gearbox`, `transmission`, `body_type`, `region`.

Flagi przyjmują wartość 1, gdy ogłoszenie deklaruje daną cechę, oraz 0, gdy jej nie deklaruje. W formularzu odpowiadają im opcje **Tak / Nie / Nie wiem**; „Nie wiem” jest traktowane jak brak deklaracji.

### Trening artefaktu

```powershell
python scripts/train_model.py data/processed/full-2026-11-01.csv `
  --output-dir models --coverage 0.8
```

Skrypt zapisuje:

- `models/price-lightgbm.joblib` — model, mapę kategorii i kalibrator przedziału,
- `models/manifest.json` — metadane wymagane przez runtime,
- `results/production/training-metrics.json` — metryki i liczebności.

Skrypt nie nadpisuje istniejącego artefaktu bez `--force`. Historyczny model odniesienia Ridge jest w `models/experiments/price-ridge.joblib`.

## API wyceny (Lab 5)

API znajduje się w `app/main.py` i udostępnia `POST /predict`. Uruchomienie lokalne:

```powershell
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Żądanie zawiera parametry samochodu używanego, opcjonalne flagi stanu i historię oraz `asking_price_pln`. API zwraca prognozę, przedział niepewności i ocenę ceny oferty. Zgodny artefakt jest w `models/price-lightgbm.joblib` (wersja `lgbm-used-v1`, dane `otomoto-2026-11-01`), a manifest w `models/manifest.json`. Gdy plików brakuje lub są niezgodne, poprawne żądanie zwraca `503 model_not_ready` i nie podstawia ceny `0`.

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

Dla tej próbki artefakt zwraca prognozę ok. 71 547 PLN, przedział ok. 61 258–83 565 PLN i etykietę `around_estimate`. Wartości zależą od wersji artefaktu, więc testy sprawdzają kontrakt, a nie jedną zapamiętaną liczbę.

Opcjonalne pola stanu i historii:

`damaged`, `registered_pl`, `first_owner`, `no_accident`, `service_aso`, `imported`.

Przyjmują `true`, `false` albo `null`. `null` oznacza „nie wiem” i jest traktowane jak brak deklaracji (0). Stare żądania bez tych pól nadal działają.

Testy:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

## Frontend React — formularz wyceny (#3)

Frontend znajduje się w `frontend/` i realizuje formularz UC-01: parametry auta, stan i historię, cenę ofertową, walidację pól, prognozę, przedział i etykietę `below_estimate` / `around_estimate` / `above_estimate`. Formularz podpowiada marki, modele (na podstawie marki), paliwo, napęd, typ nadwozia i województwo. Pola stanu i historii mają trzy opcje: **Tak**, **Nie**, **Nie wiem**. Nie ma logowania ani historii wycen.

```powershell
cd frontend
npm install
npm run dev
```

Vite działa na `http://localhost:5173` i proxuje `POST /predict` do API na `http://127.0.0.1:8000`, więc backend trzeba uruchomić w osobnym terminalu. Inny adres API można ustawić przez `VITE_API_BASE_URL` (np. w `.env.local`); API domyślnie dopuszcza CORS dla `http://localhost:5173` i `http://127.0.0.1:5173` (lista w `CORS_ORIGINS`). Błędy 400, 422, 500 i 503 są pokazywane jako komunikaty, bez zastępczej ceny ani wartości `0`.

Testy i build:

```powershell
cd frontend
npm test
npm run build
```

## Eksport pojedynczej wyceny (CLI)

Ten sam przepływ UC-01 można uruchomić bez serwera HTTP i zapisać wynik do pliku JSON. Wejście ma format żądania `POST /predict`, a wynik zawiera parametry wejściowe, prognozę, przedział, jednostkę `PLN`, metodę oraz wersje modelu i danych.

```powershell
python -m src.main --input data/test/forecast-request.json `
  --output results/production/forecast.json
```

Przykład oczekiwanego wyjścia (wartości mogą się różnić zależnie od wersji artefaktu):

```text
INFO: Zapisano wynik: results/production/forecast.json
INFO: Prognoza: 71547.45 PLN, przedział: 61257.85-83565.38 PLN, ocena: around_estimate
```

Wynik w pliku ma postać:

```json
{
  "schema_version": "1.0",
  "generated_at": "2026-12-06T20:24:56Z",
  "input": {"make": "Toyota", "model": "Corolla", "asking_price_pln": 64000.0},
  "result": {
    "estimated_price_pln": 71547.45,
    "prediction_interval_pln": {"lower": 61257.85, "upper": 83565.38},
    "asking_price_pln": 64000.0,
    "comparison": "around_estimate",
    "currency": "PLN",
    "method": "lightgbm_log_target",
    "model_version": "lgbm-used-v1",
    "data_version": "otomoto-2026-11-01"
  }
}
```

Istniejącego pliku nie nadpisuje bez `--force`. Błędne dane wejściowe, brak modelu lub błąd predykcji kończą się komunikatem i kodem różnym od zera, bez tworzenia pliku wyniku.

## Testy automatyczne i pomiar czasu

Workflow `.github/workflows/check.yml` uruchamia testy na `push` i `pull_request`, zapisuje raport JUnit i publikuje go jako artefakt GitHub Actions.

```powershell
python -m pytest tests -v --junitxml=results/lab7/pytest.xml
```

Pomiar czasu pojedynczej wyceny przez CLI (minimum 5 powtórzeń po rozgrzewce, kryterium mediany ≤ 2,0 s):

```powershell
python scripts/benchmark.py --repeats 5 --warmup 1 --criterion-seconds 2.0
```

Wyniki trafiają do `results/lab7/timing.csv`, a szczegóły pomiaru i statusy wymagań opisuje [docs/tests.md](docs/tests.md).

## Model odniesienia Ridge (Lab 4)

W eksperymencie porównawczym Ridge na `log1p(price_pln)` z 12 cechami osiąga na tym samym teście MAE 14 274,89 PLN, RMSE 38 889,94 PLN, R² 0,8426 i MAPE 24,32%. Baseline mediany dla pary `make` + `model` jest wyraźnie gorszy. Opis metody, podziału i wyników znajduje się w [docs/experiment.md](docs/experiment.md). Artefakt Ridge jest zachowany w `models/experiments/price-ridge.joblib` jako model odniesienia.

## Walidacja danych i treningu

Walidacja przetworzonego zbioru:

```powershell
python -m src.data_loader data/processed/sample-clean.csv
```

Poprawny plik kończy się `Wynik: PASS` i kodem 0. Brak pliku, brak kolumny, tekst zamiast liczby, `NaN`, wartość poza zakresem, duplikat `id` lub niepoprawna data kończą się kodem 1 i komunikatem z nazwą kolumny. Loader nie uzupełnia braków.

Walidator danych treningowych sprawdza `MODEL_FEATURES`, `price_pln`, `new_used`, braki, zakresy, flagi 0/1, skończoność, wyłącznie `new_used = Używane` oraz daty. Jest wywoływany również wewnątrz `scripts/train_model.py` przed treningiem; błąd zatrzymuje zapis artefaktu.

```powershell
python scripts/validate_training_data.py data/processed/full-2026-11-01.csv --filter-used
python scripts/validate_training_data.py data/processed/sample-clean.csv --strict-columns
```

Pełny przetworzony zbiór jest duży (228 318 rekordów, 81 kolumn, ok. 90 MB), więc pozostaje lokalnie i nie trafia do repozytorium. Odtworzenie i SHA256 opisuje [docs/processing.md](docs/processing.md).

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
