# Raport końcowy projektu Marabuty

Raport opisuje wynik prac zespołu nad orientacyjną wyceną używanych samochodów osobowych. Prezentowana wersja: `v1.0.0` (tag tworzony po zamrożeniu treści). Repozytorium: <https://github.com/kollekka/Marabuty>.

## 1. Problem i użytkownik

Głównym użytkownikiem jest osoba kupująca lub sprzedająca używany samochód osobowy w Polsce; dodatkowo małe komisy i handlarze. Użytkownik chce szybko ocenić, czy cena z ogłoszenia jest poniżej, w granicach czy powyżej orientacyjnej ceny rynkowej, i mieć punkt odniesienia do negocjacji. Problem, decyzja i wymagania R1–R6 są opisane w [opisie problemu](problem.md).

Zakres wymagań obejmuje: szybką prognozę ceny w PLN (R1), przedział niepewności (R2), etykietę oceny ceny ofertowej (R3), ranking ważności cech (R4), czytelną obsługę błędów (R5) oraz jakość prognozy lepszą od baseline i MAPE ≤ ok. 15% (R6). Ostateczne statusy i zakres oceny są w [testach](tests.md) i w rozdziale 5 tego raportu.

## 2. Zakres wykonany

Zrealizowany MVP to jeden przepływ UC-01: parametry auta i cena ofertowa → walidacja → prognoza ceny i przedział → etykieta oferty. Działają:

- przygotowanie danych (`scripts/prepare_data.py`) i kontrole jakości (`scripts/quality_checks.py`), walidacja danych treningowych (`src/data_loader.py`, `scripts/validate_training_data.py`),
- model LightGBM na `log1p(price_pln)` trenowany na pełnym zbiorze aut `Używane` oraz artefakt `models/price-lightgbm.joblib` z manifestem,
- kalibrator przedziału split conformal (`app/interval.py`) i API `POST /predict` (`app/main.py`),
- formularz React (`frontend/`) oraz eksport pojedynczej wyceny do JSON przez CLI (`python -m src.main`),
- walidacja manifestu i plików wynikowych (`scripts/validate_files.py`), ranking ważności cech (`scripts/feature_importance.py`) i testy automatyczne (89 passed na wersji raportu),
- dokumentacja: [architektura](architecture.md), [model danych](data-model.md), [testy](tests.md), [przewodnik użytkownika](user-guide.md), [README](../README.md).

Czego nie ma w tej wersji:

- brak historii wycen i kont użytkowników — zapis pojedynczych wycen jest poza MVP zgodnie z [ADR-001](decisions/001-storage.md),
- brak prognozy zmian cen w czasie i cen transakcyjnych,
- formularz React nie pokazuje widoku rankingu ważności cech; ranking jest w raporcie [feature-importance](feature-importance.md),
- R6 jest spełnione: model produkcyjny osiąga MAPE 14,66% (rozdział 5),
- pełny przetworzony zbiór jest lokalny i nie jest wersjonowany; sposób odtworzenia opisuje [przetwarzanie](processing.md),
- otwarta jest luka wejścia JSON z BOM w CLI ([#20](https://github.com/kollekka/Marabuty/issues/20)).

## 3. Dane

Źródłem są publiczne ogłoszenia Otomoto.pl pozyskane własnym eksportem opartym na `MrKabas/Otomoto-Scraper` (MIT). Pełny eksport `data/full-2026-11-01.csv` ma 233 040 rekordów i 103 kolumny, a migawka pochodzi z 2026-11-01. Próbka techniczna `data/processed/sample-clean.csv` ma 25 rekordów i 81 kolumn i służy do testów, nie do wnioskowania o rynku. Pełny zbiór po przetworzeniu `data/processed/full-2026-11-01.csv` ma 228 318 rekordów i 81 kolumn; pozostaje lokalnie (ok. 90 MB) i ma SHA256 `383ACA4D448CB2E7B73EC54A7EF123D678E66F6C3B168A3EAE6498292DB9ED55`.

Ceny są ofertowe, nie transakcyjne. Zakres i braki opisują [ocena danych](data.md), [słownik danych](data-dictionary.md) oraz [przetwarzanie](processing.md). Dane osobowe sprzedawców nie są używane jako cechy i nie są publikowane.

## 4. Metoda i architektura

Metoda to regresja Ridge (`alpha=1.0`) na `log1p(price_pln)` z imputacją i one-hot encodingiem dopasowanym tylko na zbiorze treningowym. Baseline to mediana ceny dla pary `make`+`model`, z fallbackiem do mediany marki i mediany globalnej. Kontrakt eksperymentu, podział 80/20 i 70/30, ziarno 42, metryki MAE/RMSE/R²/MAPE oraz ręczny rachunek opisuje [eksperyment](experiment.md).

Model produkcyjny `lgbm-used-v1` jest trenowany na pełnym zbiorze `Używane` (203 698 rekordów); dane podzielono na 142 588 wierszy treningowych, 30 555 kalibracyjnych i 30 555 testowych. Przedział jest wyznaczany metodą Mondrian split conformal w skali `log1p` (`split_conformal_mondrian_log_price_band`) z nominalnym pokryciem 0,8; szczegóły i ograniczenia są w [opisie przedziału](interval.md).

Architektura: formularz React wysyła JSON do FastAPI `POST /predict`, walidator `PredictRequest` sprawdza pola, `PredictionRuntime` wczytuje artefakt i manifest, pipeline oblicza prognozę, kalibrator zwraca granice, a endpoint porównuje cenę ofertową z przedziałem i zwraca `PredictResponse`. Pełny opis, diagramy i kontrakt API są w [architekturze](architecture.md); model logiczny i fizyczny w [modelu danych](data-model.md) i [modelu fizycznym](data-model-physical.md). Wynik nie jest zapisywany jako historia (ADR-001).

## 5. Wyniki i ocena

### 5.1. Jakość względem baseline (Lab 4, próbka 25 rekordów)

Dane: `data/processed/sample-clean.csv`, 25 rekordów, migawka `otomoto-2026-11-01`, ceny ofertowe w PLN, `Ridge(alpha=1.0)` na `log1p(price_pln)`, ziarno 42. Metryki na teście:

| Podział | Metoda | n train / test | MAE [PLN] | RMSE [PLN] | R² | MAPE [%] |
|---|---|---:|---:|---:|---:|---:|
| 80/20 | baseline (mediana marki i modelu) | 20 / 5 | 185 699,90 | 350 138,20 | −0,2127 | 149,84 |
| 80/20 | Ridge | 20 / 5 | 39 530,62 | 65 989,83 | 0,9569 | 33,35 |
| 70/30 | baseline | 17 / 8 | 135 692,44 | 280 966,13 | −0,1587 | 137,49 |
| 70/30 | Ridge | 17 / 8 | 20 386,01 | 30 384,92 | 0,9864 | 25,84 |

W eksperymencie na próbce 25 rekordów Ridge ma niższe MAE i RMSE oraz wyższe R² niż baseline w obu podziałach, ale MAPE 33,35% i 25,84% przekracza próg ok. 15%. Model produkcyjny LightGBM na pełnym zbiorze osiąga 14,66% MAPE. Tolerancja odtworzenia Lab 7 wynosi 0,01 PLN; zmierzona różnica prognoz i metryk nie przekroczyła 0,0050 PLN. Źródła: [results/lab4/comparison.csv](../results/lab4/comparison.csv), [results/lab4/sensitivity/comparison.csv](../results/lab4/sensitivity/comparison.csv), [eksperyment](experiment.md), [testy](tests.md).

### 5.2. Model produkcyjny i przedział (pełny zbiór)

Model `lgbm-used-v1`, dane `otomoto-2026-11-01`, 203 698 rekordów `Używane`, podział 142 588 / 30 555 / 30 555 (train/kalibracja/test). Na teście 30 555 wierszy: MAE 8 857,86 PLN, RMSE 26 909,78 PLN, R² 0,9246, MAPE 14,66%; pokrycie empiryczne przedziału 0,806 przy nominalnym 0,8, mediana szerokości 17 686,08 PLN. Pełny zbiór jest innym zbiorem testowym niż próbka 25 rekordów, więc metryk nie należy porównywać wprost. Źródła: [models/manifest.json](../models/manifest.json), [results/production/training-metrics.json](../results/production/training-metrics.json), [przedział](interval.md).

### 5.3. Testy, walidacja i wydajność

- `python -m pytest -q` na wersji raportu: **89 passed**, 23,27 s.
- Kontrola jakości próbki: 10 PASS, 0 FAIL; loader: `PASS`, 25 rekordów i 81 kolumn.
- T-01: prognoza `10 932,13 PLN` dla ręcznego rachunku Lab 4.
- CLI: poprawna próbka daje `71 547,45 PLN`, przedział `61 257,85–83 565,38 PLN`, `around_estimate`; błędne wejście daje kod 1 bez pliku.
- T-10: mediana czasu CLI **1,501 s** (5 powtórzeń, Windows 11, Python 3.9.13), limit 2,0 s — PASS. To pomiar jednej maszyny, nie gwarancja produkcyjna.
- Kontrola mutacyjna T-01/T-02: przesunięcie granicy minimalnej historii zostało wykryte, zmiana cofnięta.

Źródła: [testy](tests.md), [results/lab7/pytest.xml](../results/lab7/pytest.xml), [results/lab7/timing.csv](../results/lab7/timing.csv), [log odtworzenia CLI](../data/test/lab7-repro-cli.log).

### 5.4. Statusy wymagań

| Wymaganie | Kryterium | Dowód | Status i zakres |
|---|---|---|---|
| R1 | Szybka orientacyjna cena w PLN | T-01, T-10, CLI | **spełnione** — poprawność i dodatni wynik; mediana 1,501 s na jednej maszynie |
| R2 | Prognoza z dolną i górną granicą przedziału | API/CLI/formularz, manifest, `results/production` | **spełnione** — pokrycie 0,806; wymaga walidacji na nowych migawkach i skrajnych autach |
| R3 | Etykieta `below/around/above` | `tests/test_api.py`, `tests/test_main.py` | **spełnione** — logika API/CLI; formularz React nie był testowany przez A |
| R4 | Ranking cech i wykres dla trzech metod | [feature-importance](feature-importance.md), `results/feature-importance/` | **spełnione w raporcie** — ranking i wykres; brak widoku w React; wynik zależny od modelu, nie przyczynowy |
| R5 | Czytelne błędy i brak ceny 0 | `tests/test_calculation.py`, `tests/test_api.py`, `tests/test_main.py`, `tests/test_training_validation.py` | **spełnione dla udokumentowanych błędów** — otwarta luka JSON z BOM ([#20](https://github.com/kollekka/Marabuty/issues/20)) |
| R6 | Lepsze MAE/RMSE/R² niż baseline i MAPE ≤ ok. 15% | `results/production/training-metrics.json` | **spełnione** — MAE 8 857,86 PLN, RMSE 26 909,78 PLN, R² 0,9246, MAPE 14,66% |

Statusy pochodzą z [testów](tests.md). „Spełnione w prototypie” nie oznacza potwierdzenia użyteczności w organizacji ani jakości rynkowej; takich badań nie wykonano.

### 5.5. Trzy najważniejsze stwierdzenia

| Stwierdzenie | Co je potwierdza | Czego nie wolno wywnioskować |
|---|---|---|
| LightGBM poprawia MAE, RMSE, R² i MAPE względem baseline i modelu Ridge. | Tabela modelu produkcyjnego, pliki `results/production/`; R6 w [testach](tests.md) | Próg 15% jest spełniony na teście pełnego zbioru, ale wynik nadal dotyczy jednej migawki i cen ofertowych. |
| Aplikacja realizuje UC-01 end-to-end: poprawny JSON daje prognozę, przedział i etykietę, a błąd daje kod ≠ 0 bez ceny 0. | 89 testów, T-01, T-07–T-09, T-10, log CLI | Nie wolno twierdzić, że interfejs jest gotowy produkcyjnie: brak testów użyteczności, formularz React nie był oceniany przez A, a wejście z BOM jest nieobsłużone (#20). |
| Wynik jest identyfikowalny przez `model_version`, `data_version` i SHA256 danych, a prezentowana wersja ma tag `v1.0.0`. | `models/manifest.json`, [przetwarzanie](processing.md), [testy](tests.md), tag/release | Nie wolno twierdzić, że dane są aktualne poza migawką 2026-11-01 ani że dostępne są ceny transakcyjne lub historia zmian cen. |

## 6. Użycie i odtworzenie

Prezentowana wersja to tag `v1.0.0`. Hash commita taga jest zapisany w opisie wydania na GitHubie lub w Issues, a nie w tym pliku — plik jest częścią wersji, którą taguje. Punkt wejścia: [README](../README.md) (instalacja, uruchomienie, dokumentacja) oraz [przewodnik użytkownika](user-guide.md) (dane wejściowe, krok po kroku, interpretacja i błędy).

### 6.1. Instalacja i testy

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Oczekiwane: instalacja bez błędu i **89 passed** (stan przed utworzeniem taga; po zmianie kodu lub danych testy trzeba powtórzyć). Testy pełnego zestawu na wersji raportu: 23,27 s.

### 6.2. Główny przepływ API i CLI

```powershell
python -m uvicorn app.main:app --port 8000
python -m src.main --input data/test/forecast-request.json --output results/lab8/demo-01.json
```

Dla `data/test/forecast-request.json` oczekiwany jest kod 0, prognoza ok. 71 547,45 PLN, przedział ok. 61 257,85–83 565,38 PLN, `around_estimate`, `PLN`, `lgbm-used-v1` i `otomoto-2026-11-01`. Wynik CLI nie nadpisuje istniejącego pliku bez `--force`.

### 6.3. Odtworzenie danych i modelu

Pełny przetworzony CSV jest lokalny i nie jest wersjonowany. Odtworzenie wymaga źródłowego `data/full-2026-11-01.csv`:

```powershell
python scripts/prepare_data.py data/full-2026-11-01.csv data/processed/full-2026-11-01.csv
python scripts/quality_checks.py data/processed/full-2026-11-01.csv
python scripts/train_model.py data/processed/full-2026-11-01.csv --output-dir models --coverage 0.8
```

Oczekiwane: 228 318 rekordów i 81 kolumn, 10/10 kontroli, SHA256 `383ACA4D448CB2E7B73EC54A7EF123D678E66F6C3B168A3EAE6498292DB9ED55`, artefakt `lgbm-used-v1`. Szczegóły: [przetwarzanie](processing.md); metryki: [results/production/training-metrics.json](../results/production/training-metrics.json).

### 6.4. Sprawdzenie w nowym katalogu i dostęp bez logowania

Wersję odbiera osoba B po utworzeniu taga: `git clone --branch v1.0.0 --single-branch <URL> projekt-odbior`, porównanie `HEAD` z `git rev-parse 'v1.0.0^{commit}'`, instalacja według README, testy oraz poprawny i błędny przypadek. Wynik odbioru trafia do opisu wydania lub Issue; tag nie jest przesuwany.

### 6.5. Sprawdzenie linków i dostępu bez logowania (A5)

Sprawdzenie wykonano 2026-11-29 na gałęzi `feature/lab8-report`. Repozytorium <https://github.com/kollekka/Marabuty> otwiera się publicznie bez logowania i pokazuje README, dokumentację oraz historię.

| Sprawdzenie | Wynik |
|---|---|
| Linki względne w `docs/report.md` | 78 linków, 0 brakujących plików; 23 linki zewnętrzne prowadzą do publicznego repozytorium GitHub (Issues/PR/commity). |
| Linki w README do repozytorium | README linkuje `docs/user-guide.md`, ale **nie linkuje jeszcze** `docs/report.md`, `docs/presentation.md` ani taga `v1.0.0`; to zadanie C3 przed wydaniem. |
| Prywatne dane i sekrety | Brak kluczy, haseł, prywatnych ścieżek i danych osobowych w raporcie, prezentacji i linkach. |
| Widoczność plików Lab 8 | `docs/report.md` i `docs/presentation.md` są na gałęzi roboczej; po scaleniu zmian będą widoczne w `main` i w tagu. |
| Karta projektu | Nie kopiowano karty projektu ani danych osobowych sprzedawców. |

Wniosek: raport i jego linki są spójne. Brak linku README do raportu, prezentacji i taga jest jawnie zapisany jako zadanie C3, a nie ukryty; bez niego punkt wejścia jest niepełny.


## 7. Ograniczenia i rozwój

- Jedna migawka z 2026-11-01 i ceny ofertowe, nie transakcyjne; brak historii cen i drugiej migawki uniemożliwia ocenę zmian w czasie.
- Próbka Lab 4 ma 25 rekordów i 5–8 obserwacji testowych; pojedynczy błąd mocno zmienia metryki. Pełny zbiór jest inny i nie zastępuje backtestu czasowego.
- MAPE 14,66% spełnia próg R6 na teście, ale wynik dotyczy jednej migawki i cen ofertowych; potrzebna jest walidacja na kolejnych danych.
- Przedział Mondrian split conformal ma pokrycie 0,806 na jednym teście i nie gwarantuje pokrycia na skrajnych autach, nowych markach i przyszłych migawkach.
- Ranking cech jest zależny od modelu i jednego uruchomienia; nie jest wnioskiem przyczynowym. Formularz React nie pokazuje rankingu.
- Brak cen transakcyjnych, historii wycen i kont użytkowników; zapis wyników jest poza MVP (ADR-001).
- Pełny przetworzony CSV jest lokalny (ok. 90 MB) i nie jest wersjonowany; odtworzenie wymaga źródłowego eksportu.
- CLI nie czyta JSON z BOM ([#20](https://github.com/kollekka/Marabuty/issues/20)).
- Kierunki rozwoju: nowe migawki i podział czasowy, walidacja przedziału na nowych danych, obniżenie MAPE, widok rankingu w React, obsługa BOM, testy użyteczności z użytkownikami, ewentualne ceny transakcyjne po pozyskaniu wiarygodnego źródła.

## 8. Wkład zespołu i źródła

### 8.1. `kollekka` (Adrian Świeca) — dane, walidacja, konfiguracja, raport i audyt

Rezultat: warstwa danych i walidacji oraz integracja artefaktu z API.

- `src/data_loader.py` i `tests/test_data_loader.py`: ładowanie i walidacja przetworzonego CSV (brak pliku/kolumny, typy, `NaN`, zakresy, `id`, daty) bez imputacji; 12 testów. [PR #14](https://github.com/kollekka/Marabuty/pull/14).
- Pełny przetworzony zbiór i wersjonowanie migawki: 228 318 rekordów, 81 kolumn, 10/10 kontroli, SHA256 `383ACA4D…9ED55`; opis w [przetwarzaniu](processing.md). [#6](https://github.com/kollekka/Marabuty/issues/6).
- Integracja `POST /predict` z artefaktem `lgbm-used-v1` i kalibratorem: manifest, `app/interval.py`, `scripts/train_model.py`, testy integracyjne. [#2](https://github.com/kollekka/Marabuty/issues/2).
- Przegląd spójności UC-01 i kontraktu (F1–F6) oraz uzupełnienie słownika danych. [#9](https://github.com/kollekka/Marabuty/issues/9).
- Lab 7: plan T-01–T-06, `tests/test_calculation.py`, kontrola mutacyjna i regresyjna, sprawdzenie dokumentacji, statusy R1/R3/R5. [PR #21](https://github.com/kollekka/Marabuty/pull/21).
- Lab 8: raport końcowy, audyt gotowości, sprawdzenie linków i dostępności; ten dokument.

### 8.2. `MrKabas` (Kacper Stopa) — metoda, ocena, demonstracja i odbiór wersji

Rezultat: metoda Ridge, kalibrator przedziału, ocena jakości i test integracyjny.

- Metoda `src/method.py` z ręcznym wynikiem `10 932,13 PLN` i testami. [PR #16](https://github.com/kollekka/Marabuty/pull/16), [#1](https://github.com/kollekka/Marabuty/issues/1).
- Kalibrator przedziału split conformal i walidacja R2. [#4](https://github.com/kollekka/Marabuty/issues/4), [przedział](interval.md).
- Metadane świeżości i unikalne katalogi uruchomień (#8), ranking cech dla trzech metod (#5), walidacja manifestu i plików wynikowych (#11); [PR #17](https://github.com/kollekka/Marabuty/pull/17).
- Lab 7: `tests/test_integration.py` (T-07–T-09), `scripts/compare_lab4_quality.py`, `results/lab7/analytical-observations.csv`, `results/lab7/quality-summary.json`, ocena sekcji 4 i statusy R2/R4/R6; [PR #19](https://github.com/kollekka/Marabuty/pull/19).
- Lab 8: scenariusz demonstracji, slajdy, próba z pomiarem czasu, eksport PDF i odbiór wersji `v1.0.0` — wynik w [prezentacji](presentation.md) i w opisie wydania/Issue (po zamrożeniu treści).

### 8.3. `Hjartlos` (Bartłomiej Taper) — interfejs, integracja, automatyzacja, wydanie i wkład

Rezultat: interfejs API/CLI, formularz React, walidacja treningowa, automatyzacja i przygotowanie wydania.

- Interfejs CLI i eksport wyniku: `src/main.py`, `tests/test_main.py`, wynik z jednostką, parametrami i wersjami, ochrona przed nadpisaniem; commit [`daafb0d`](https://github.com/kollekka/Marabuty/commit/daafb0d).
- Formularz React i walidator danych treningowych (`frontend/`, `scripts/validate_training_data.py`); [#3](https://github.com/kollekka/Marabuty/issues/3), [#7](https://github.com/kollekka/Marabuty/issues/7), commit [`f5a1967`](https://github.com/kollekka/Marabuty/commit/f5a1967).
- CI i pomiar: `.github/workflows/check.yml`, `scripts/benchmark.py`, `results/lab7/timing.csv`, stabilizacja SHA256 próbki w `.gitattributes`; commity [`e9c54ae`](https://github.com/kollekka/Marabuty/commit/e9c54ae), [`5b864e9`](https://github.com/kollekka/Marabuty/commit/5b864e9), [`fa07b33`](https://github.com/kollekka/Marabuty/commit/fa07b33).
- Dokumentacja użytkowa i przegląd: `docs/user-guide.md`, README, `docs/tests.md` sekcja 3; commit [`4e9b136`](https://github.com/kollekka/Marabuty/commit/4e9b136), [`af360cb`](https://github.com/kollekka/Marabuty/commit/af360cb).
- Lab 8: README jako punkt wejścia, kontrola gotowości, tag `v1.0.0`, release i Issues po dyskusji — zadania C5/C6, wykonywane po zamrożeniu treści.

Liczba commitów w `git shortlog` nie jest miarą wkładu: część pracy została scalona przez PR z wieloma commitami, a część powstała w parach (np. przeglądy A/B). Dlatego powyżej podano rezultaty i linki do PR/commitów, a nie ranking commitów.

### 8.4. Audyt gotowości Lab 1–8

Stan na 2026-11-29, przed utworzeniem taga `v1.0.0`.

| Etap | Co sprawdzono | Dowód / miejsce | Braki i wpływ |
|---|---|---|---|
| Lab 1 — problem | użytkownik, decyzja, wymagania R1–R6 | [problem](problem.md) | Brak ilościowego badania użytkowników; ogranicza ocenę użyteczności, nie działanie MVP. |
| Lab 2 — dane | źródło, licencja, braki, sample | [dane](data.md), [słownik](data-dictionary.md) | Brak cen transakcyjnych i drugiej migawki; ogranicza ocenę aktualności i jakości rynkowej. |
| Lab 3 — przetwarzanie | czyszczenie, kontrole, powtarzalność | [przetwarzanie](processing.md), `scripts/prepare_data.py`, `scripts/quality_checks.py` | Pełny CSV lokalny, nie w repo; odtworzenie wymaga źródłowego eksportu. |
| Lab 4 — eksperyment | baseline vs Ridge, metryki, ręczny rachunek | [eksperyment](experiment.md), `results/lab4/` | Próbka 25 rekordów, MAPE > 15%; wynik orientacyjny. |
| Lab 5 — architektura | UC-01, model danych, ADR, diagramy | [architektura](architecture.md), [model danych](data-model.md), [ADR-001](decisions/001-storage.md) | Brak historii wycen (świadome MVP). |
| Lab 6 — MVP | dane → model → API/CLI, artefakt, README | [implementacja](implementation.md), `models/`, `results/lab6/`, [README](../README.md) | Brak testów użyteczności; formularz React nie był oceniany przez A. |
| Lab 7 — testy | T-01–T-12, jakość, pomiar, CI | [testy](tests.md), `tests/`, `results/lab7/`, `.github/workflows/check.yml` | Otwarta luka BOM ([#20](https://github.com/kollekka/Marabuty/issues/20)); R6 spełnione dla modelu produkcyjnego. |
| Lab 8 — prezentacja | raport, scenariusz, slajdy, tag, odbiór | ten raport, [prezentacja](presentation.md), `presentation/`, tag `v1.0.0` | `slides.pdf`, tag i release powstają po zamrożeniu (B4, C5, B5, C6); do tego czasu brak dowodu wydania. |

### 8.5. Źródła

| Źródło | Autor / instytucja | Tytuł / adres | Data dostępu |
|---|---|---|---|
| Dane główne | Otomoto.pl (Grupa OLX); eksport: Kacper Stopa, `MrKabas/Otomoto-Scraper` (MIT) | Publiczne ogłoszenia Otomoto, `data/full-2026-11-01.csv`; <https://www.otomoto.pl/>, <https://github.com/MrKabas/Otomoto-Scraper> | eksport 2026-11-01, uzupełnienie 2026-11-02 |
| Dane alternatywne | Bartosz Pieniak / Kaggle | „Poland cars for sale dataset”, <https://www.kaggle.com/datasets/bartoszpieniak/poland-cars-for-sale-dataset> | 2026-11-02 (Lab 2) |
| Literatura — regresja | James, Witten, Hastie, Tibshirani | *An Introduction to Statistical Learning*, 2nd ed., 2021, rozdz. 3; <https://www.statlearning.com/> | 2026-11-02 (Lab 4) |
| Literatura — wycena aut | Bukvić, Pašagić Škrinjar, Fratrović, Abramović | *Price Prediction and Classification of Used-Vehicles Using Supervised Machine Learning*, *Sustainability* 14(24), 17034, 2022; <https://doi.org/10.3390/su142417034> | 2026-11-02 (Lab 4) |

### 8.6. Użycie AI

Asystent AI (opencode) był używany do redakcji i porządkowania dokumentacji, propozycji list kontrolnych, testów i przeglądu spójności. AI nie było źródłem danych ani wyników: wszystkie liczby w raporcie pochodzą z plików `results/`, `models/manifest.json` i logów testów, a parametry eksperymentu nie były zmieniane po zobaczeniu wyników. AI nie generowało danych, nie tworzyło bibliografii od zera i nie publikowało sekretów. Użycie AI w Lab 4 i Lab 7 opisują [eksperyment](experiment.md) i [testy](tests.md).

Sprawdzenie spójności: porównano wartości w rozdziale 5 z `results/lab4/comparison.csv`, `results/production/training-metrics.json` i `docs/tests.md`; nie znaleziono sprzeczności. Status R6 jest „spełnione” dla modelu produkcyjnego.
