# Prognozowanie cen używanych samochodów osobowych

Projekt zespołu **Marabuty**: model regresyjny i narzędzie do orientacyjnej wyceny samochodów używanych na polskim rynku ogłoszeń.

## Problem

Cena samochodu używanego zależy jednocześnie od wielu cech, a ogłoszenia podobnych aut różnią się na tyle mocno, że kupujący i sprzedający nie mają prostego punktu odniesienia. Projekt sprawdza, jak dokładnie można przewidzieć cenę ofertową na podstawie parametrów pojazdu i które cechy wpływają na nią najsilniej.

## Zespół

- Kacper Stopa
- Adrian Świeca
- Bartłomiej Taper

## Dokumentacja

- [Opis problemu](docs/problem.md)
- [Ocena źródła danych](docs/data.md)
- [Słownik danych](docs/data-dictionary.md)
- [Architektura i UC-01](docs/architecture.md)
- [Model logiczny danych](docs/data-model.md)
- [Model fizyczny — schemat plików](docs/data-model-physical.md)
- [ADR-001: zapis wyników i artefaktu modelu](docs/decisions/001-storage.md)
- [Przegląd UC-01 (C5)](docs/reviews/uc-01.md)
- [Zadania Lab 5](docs/issues/data-model.md)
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
python scripts/compare_methods.py data/processed/sample-clean.csv --output-dir results/lab4 --test-size 0.2 --seed 42
```

### Próba wrażliwości (70/30)

```bash
python scripts/compare_methods.py data/processed/sample-clean.csv --output-dir results/lab4/sensitivity --test-size 0.3 --seed 42
```

Zmienia się wyłącznie `--test-size`. Ziarno 42 i `alpha=1.0` pozostają bez zmian, a wyniki wrażliwości trafiają do osobnego katalogu i nie nadpisują wyników podstawowych.

### Pliki wynikowe

| Plik | Zawartość |
|---|---|
| `results/lab4/comparison.csv` | 2 wiersze — baseline i ridge dla podziału 80/20; kolumny `split`, `test_size`, `seed`, `method`, `n_train`, `n_test`, `mae_pln`, `rmse_pln`, `r2`, `mape_pct` |
| `results/lab4/observations.csv` | 5 wierszy testowych — rzeczywista cena, prognozy obu metod, błędy bezwzględne i APE |
| `results/lab4/sensitivity/comparison.csv` | te same kolumny dla podziału 70/30 (17/8) |
| `results/lab4/sensitivity/observations.csv` | 8 wierszy testowych dla podziału 70/30 |

Skrypt sprawdza wejście (wymagane kolumny, brak braków, ceny dodatnie), blokuje nadpisanie pliku wejściowego i wypisuje wzory metryk wraz z ręcznym przykładem na trzech liczbach.

## API wyceny (Lab 5)

API znajduje się w `app/main.py` i udostępnia `POST /predict`. Uruchomienie lokalne:

```powershell
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Żądanie zawiera parametry samochodu używanego oraz `asking_price_pln`. API zwraca prognozę, przedział niepewności i ocenę ceny oferty. Zgodny artefakt jest w `models/price-ridge.joblib` (wersja `ridge-used-v1`, dane `otomoto-2026-11-01`), a manifest w `models/manifest.json`. Gdy plików brakuje lub są niezgodne, poprawne żądanie zwraca `503 model_not_ready` i nie podstawia ceny `0`.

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

## Lab 6: walidacja danych i trening artefaktu

Walidacja przetworzonego zbioru (A):

```powershell
python -m src.data_loader data/processed/sample-clean.csv
```

Poprawny plik kończy się `Wynik: PASS` i kodem 0. Brak pliku, brak kolumny, tekst zamiast liczby, `NaN`, wartość poza zakresem, duplikat `id` lub niepoprawna data kończą się kodem 1 i komunikatem z nazwą kolumny. Loader nie uzupełnia braków.

Pełny przetworzony zbiór jest duży (228 318 rekordów, 81 kolumn, ok. 90 MB), więc pozostaje lokalnie i nie trafia do repozytorium. Odtworzenie i SHA256 opisuje [docs/processing.md](docs/processing.md). Trening artefaktu:

```powershell
python scripts/train_model.py data/processed/full-2026-11-01.csv `
  --output-dir models --coverage 0.8
```

Trening na pełnym zbiorze ograniczonym do `Używane` (203 698 rekordów) dał na teście: MAE 14 274,89 PLN, RMSE 38 889,94 PLN, R² 0,8426, MAPE 24,32% i pokrycie przedziału 0,802 przy nominalnym 0,8. Metryki są w `results/lab6/training-metrics.json`. Skrypt nie nadpisuje artefaktu bez `--force`, a brak modelu oznacza `503`, nie cenę `0`.

## Lab 5: model danych i decyzja architektoniczna

- [Model logiczny](docs/data-model.md) opisuje obiekty, znaczenie pojedynczego rekordu i relacje. ERD jest **logiczny**, nie jest schematem bazy.
- [Model fizyczny](docs/data-model-physical.md) opisuje konkretny zapis plikowy: `data/`, `models/` i `results/runs/<data_version>/<run_id>/`; nie tworzymy fikcyjnej bazy.
- [ADR-001](docs/decisions/001-storage.md) uzasadnia wybór plików zamiast SQLite/PostgreSQL, podaje koszty i warunek ponownego rozważenia.
- [Przegląd UC-01](docs/reviews/uc-01.md) zawiera ustalenia F1–F10 i poprawki; zadania są w [indeksie Lab 5](docs/issues/data-model.md) oraz w GitHub Issues.
- Kod ERD do wklejenia w Mermaid Live Editor: [`docs/diagrams/data-model-erd.mmd`](docs/diagrams/data-model-erd.mmd).
