# Testowanie i ocena rezultatów

Dokument zbiera kontrakt testów, plan przypadków, dziennik uruchomień, pomiar niefunkcjonalny, ocenę wyników i statusy wymagań. Sekcje 1–2 oraz 6–7 prowadzi `kollekka` (Adrian Świeca), sekcję 3 `Hjartlos` (Bartłomiej Taper), a sekcję 4 `MrKabas` (Kacper Stopa). Tabelę statusów wymagań każda osoba uzupełnia tylko dla przypisanych jej wymagań.

## 1. Zakres i wersje

### Kontrakt testów

| Ustalenie | Wartość |
|---|---|
| Sprawdzany commit i gałąź bazowa | `a4c338f` (`main`) + `4a95086` (`feature/lab7-tests`); scalenie PR #21 |
| Próbka testowa | `data/processed/sample-clean.csv`, 25 rekordów i 81 kolumn, SHA256 `E587E282D0A2F5D449F0330338033C9D074216A22718CF4199F0F5DA0D189A5B`; pełny zbiór lokalny `data/processed/full-2026-11-01.csv` (228 318 rekordów, `data_version = otomoto-2026-11-01`) |
| Artefakt modelu | `models/price-ridge.joblib` i `models/manifest.json`, `model_version = ridge-used-v1` |
| Środowisko pomiaru C | Windows 11 (NT 10.0.26200), Python 3.9.13, pandas 2.3.3, scikit-learn 1.6.1, fastapi 0.128.8, pytest 8.4.2; CI: Ubuntu, Python 3.13 |
| Wymagania i właściciele oceny | R1: `kollekka` (poprawność i dodatni wynik); czas dodatkowo `Hjartlos`; R2: `MrKabas` (pokrycie przedziału); R3: `kollekka` (reguła etykiety); R4: `MrKabas` (ranking cech); R5: `kollekka` (walidacja i komunikaty); R6: `MrKabas` (jakość względem eksperymentu bazowego i MAPE) |
| Zakresy ID testów | `kollekka`: T-01–T-06, `MrKabas`: T-07–T-09, `Hjartlos`: T-10–T-12 |
| Pliki testów | `kollekka`: `tests/test_calculation.py`, `MrKabas`: `tests/test_integration.py`, `Hjartlos`: `scripts/benchmark.py` |
| Polecenie uruchomienia | `python -m pytest tests -v --junitxml=results/lab7/pytest.xml` |
| Kryterium jakości z eksperymentu bazowego | Ridge 80/20: MAE = 39 530,62 PLN, RMSE = 65 989,83 PLN, R² = 0,9569, MAPE = 33,35%; Ridge 70/30: MAE = 20 386,01 PLN, RMSE = 30 384,92 PLN, R² = 0,9864, MAPE = 25,84%. Tolerancja różnicy MAE i prognoz: 0,01 PLN dla tej samej próbki i podziału |
| Kryterium niefunkcjonalne | Czas pojedynczej wyceny przez CLI (`python -m src.main`) z gotowym artefaktem: mediana ≤ 2,0 s, co najmniej 5 powtórzeń po rozgrzewce; zakres pomiaru bez instalacji i bez treningu modelu |
| Zależności testowe | `requirements-dev.txt` prowadzi `Hjartlos`; testy korzystają z pytest, pandas, numpy, scikit-learn, pydantic, fastapi |
| Zasady danych | Testy działają na kopiach lub w `tmp_path`; nie modyfikują `data/raw/`, `data/processed/` ani `results/` poza jawnie zapisywanymi dowodami. W logach nie ma sekretów, danych osobowych ani prywatnych ścieżek. |

Wymagania R1–R6 pochodzą z [problemu](problem.md), a kontrakt funkcji i artefaktu z [architektury](architecture.md) oraz [eksperymentu](experiment.md).

## 2. Plan przypadków i dziennik uruchomień

### Plan przypadków T-01–T-06

Oczekiwania wyznaczono z dokumentacji i ręcznego rachunku przed uruchomieniem testów. Nie są kopią wyniku działania funkcji i nie zmienia się ich po zobaczeniu wyniku.

| ID | Wymaganie / przypadek | Wejście | Oczekiwany wynik | Podstawa oczekiwania |
|---|---|---|---|---|
| T-01 | R1 — poprawny wynik dla znanej próbki | `history` = 20 wierszy train z podziału 80/20 (`random_state=42`), `vehicle` = wiersz `row_index=8` z testu (`Peugeot 2008`, 2013, 140 315 km) | Skończona cena dodatnia w PLN, `10 932,13 PLN` z tolerancją 0,01 PLN | Ręczny rachunek Ridge w `docs/experiment.md`, sekcja „Weryfikacja ręczna”: `expm1(9,2995532916) = 10 932,13 PLN` |
| T-02 | R5 — dokładna granica minimalnej historii | `history` = 20 wierszy, `min_rows=20` | Skończona cena dodatnia w PLN; przypadek nie jest odrzucany | Kontrakt `MIN_HISTORY_ROWS = 20` w `src/method.py`: „co najmniej 20 wierszy”; przypadek graniczny „dokładnie tyle, ile okno” |
| T-03 | R5 — historia poniżej granicy | `history` = 19 wierszy, `min_rows=20` | `ValueError` z komunikatem zawierającym „Za krótka historia”; żadna cena nie jest zwracana | Kontrakt `MIN_HISTORY_ROWS = 20` i zasada „brak danych to błąd, nie zero” z `docs/architecture.md` |
| T-04 | R5 — pusta historia | `history` = 0 wierszy | `ValueError` z komunikatem zawierającym „Historia jest pusta”; brak ceny zastępczej | `docs/architecture.md` — brak danych kończy żądanie błędem, nie pozorną prognozą `0` |
| T-05 | R5 — niepoprawne pole pojazdu | `vehicle["year"] = "abc"` oraz `vehicle["year"] = 1949` | `ValueError` odpowiednio „Pole 'year' musi być liczbą” i komunikat o zakresie `1950-2027` | Kontrakt wejścia `year: integer` i zakres 1950–2027 w `docs/architecture.md` |
| T-06 | R1/R5 — ochrona istniejącego wyniku CLI | Istniejący plik wyjściowy `forecast.json` i poprawne wejście, bez `--force` | Kod wyjścia 1, plik wynikowy pozostaje bez zmian, nie powstaje nowy wynik | README i `docs/implementation.md`: CLI nie nadpisuje wyniku bez `--force`; błąd nie tworzy pliku |

### Dziennik uruchomień

| Data | Commit | Środowisko | ID | Wynik | Czas | Dowód |
|---|---|---|---|---|---|---|
| 2026-11-29 | `d4a56bc` | Windows 11, Python 3.13.5, pytest 9.2.0 | T-01, T-03, T-04, T-05, T-06 | PASS | 1,68 s | `data/test/lab7-quality-checks.log`, log testów A2 |
| 2026-11-29 | `d4a56bc` | Windows 11, Python 3.13.5, pandas 3.1.0 | Kontrola jakości danych z Lab 3 | PASS, 10/10 | — | `data/test/lab7-quality-checks.log` |
| 2026-11-29 | `d4a56bc` (mutacja lokalna) | Windows 11, Python 3.13.5, pytest 9.2.0 | T-01 | FAIL — oczekiwany wynik kontroli mutacyjnej; zmiana cofnięta | 1,90 s | `data/test/lab7-mutation-t01.log` |
| 2026-11-29 | `65c2486` | Windows 11, Python 3.13.5, pytest 9.2.0 | T-02 | PASS | 1,72 s | `data/test/lab7-mutation-t01.log` |
| 2026-11-29 | `26f2b6f` | Windows 11, Python 3.13.5, pytest 9.2.0 | Pełny zestaw `tests/` | PASS, 86 testów | 23,24 s | `results/lab7/pytest-01.xml`, `data/test/lab7-tests.log` |

Wpis 86 testów dotyczy stanu gałęzi A przed scaleniem B i C. Po scaleniu `main` (B + C + A) pełny zestaw `python -m pytest -q` daje **89 passed**: 82 testy B/C i 7 testów A.

## 3. Pomiar niefunkcjonalny

Sekcję prowadzi `Hjartlos` (Bartłomiej Taper). Kryterium: mediana czasu pojedynczej wyceny przez CLI ≤ 2,0 s, co najmniej 5 powtórzeń po rozgrzewce. Zakres pomiaru obejmuje start procesu, wczytanie artefaktu, walidację, predykcję i zapis JSON; nie obejmuje instalacji ani treningu.

### T-10 — czas pojedynczej wyceny

Warunki: Windows 11 (NT 10.0.26200), AMD64, Python 3.9.13, artefakt `ridge-used-v1`, wejście `data/test/forecast-request.json`, 1 przebieg rozgrzewkowy poza pomiarem, 5 pomiarów.

| Powtórzenie | n | Czas [s] | Status | Prognoza [PLN] |
|---:|---:|---:|---|---:|
| 1 | 1 | 1,472 | PASS | 70 112,82 |
| 2 | 1 | 1,477 | PASS | 70 112,82 |
| 3 | 1 | 1,512 | PASS | 70 112,82 |
| 4 | 1 | 1,501 | PASS | 70 112,82 |
| 5 | 1 | 1,537 | PASS | 70 112,82 |

Wynik: min 1,472 s, mediana **1,501 s**, średnia 1,500 s, max 1,537 s. Kryterium mediana ≤ 2,0 s — **PASS**. Każdy przebieg zwrócił poprawną prognozę dodatnią, przedział zawierał prognozę, a waluta i etykieta były zgodne z kontraktem. Dowód: [`results/lab7/timing.csv`](../results/lab7/timing.csv). Odtworzenie: `python scripts/benchmark.py --repeats 5 --warmup 1 --criterion-seconds 2.0 --force`.

### T-11 — automatyzacja w GitHub Actions

Workflow `.github/workflows/check.yml` uruchamia się na `push` i `pull_request`, instaluje `requirements.txt` i `requirements-dev.txt`, wykonuje `python -m pytest tests -v --junitxml=results/lab7/pytest.xml` i zawsze publikuje raport JUnit jako artefakt `pytest-results`. Uprawnienia workflow są ograniczone do `contents: read`.

Adres workflow: <https://github.com/kollekka/Marabuty/actions/workflows/check.yml>. Lokalny przebieg tego samego polecenia dał 79 passed, a raport JUnit jest zachowany w [`results/lab7/pytest.xml`](../results/lab7/pytest.xml).

Pierwszy przebieg w Actions (commit `4e9b136`) zakończył się niepowodzeniem: `results/lab4/run.json` oczekiwał SHA256 próbki z Windows, a checkout na Ubuntu miał inne zakończenia linii. Poprawka w `.gitattributes` (`data/processed/sample-clean.csv text eol=crlf`) ustabilizowała plik między systemami. Ponowny przebieg dla commita `5b864e9` zakończył się **success**: <https://github.com/kollekka/Marabuty/actions/runs/46303684584>, a kolejny dla `fa07b33`: <https://github.com/kollekka/Marabuty/actions/runs/46303863956>.

### T-12 — kontrola poprawności pomiaru

Benchmark uznaje przebieg za poprawny tylko wtedy, gdy CLI zwróci kod 0, plik wyniku istnieje, `currency = PLN`, prognoza jest dodatnia, przedział zawiera prognozę, a `comparison` należy do dozwolonego zbioru. Wszystkie 5 pomiarów T-10 miało status PASS i tę samą prognozę 70 112,82 PLN. Benchmark nie usuwa ani nie osłabia walidacji wejścia.

### Przegląd zmiany od `MrKabas` (Kacper Stopa)

Sprawdzono `tests/test_integration.py` (T-07–T-09), `scripts/compare_lab4_quality.py` oraz wyniki `results/lab7/analytical-observations.csv` i `results/lab7/quality-summary.json` z gałęzi `feature/lab7-quality`:

- **Testy T-07–T-09:** T-07 kontroluje zawartość wyniku, jednostkę `PLN`, parametry, metodę, wersje i polskie znaki; T-08 sprawdza błędne wejście bez pliku wyniku; T-09 sprawdza brak artefaktu bez pliku wyniku. Wszystkie pliki powstają w `tmp_path`, a artefakt jest kopiowany. Oczekiwania pochodzą z dokumentacji, nie z bieżącego wyniku.
- **Porównanie jakości:** 13 przypadków testowych, 0 braków i 0 duplikatów kluczy; różnice prognoz i metryk mieszczą się w tolerancji 0,01 PLN / 0,0001 R² / 0,01 p.p. MAPE. B słusznie użył `src.method.forecast`, bo CLI i API nie przyjmują historii.
- **Uwaga do decyzji, nie blokada:** dla podziału 70/30 B obniża `min_rows` z 20 do 17, żeby odtworzyć historyczny podział. Jest to jawnie oznaczone w `quality-summary.json` (`history_guard_overridden: true`), ale osłabia kontrolę minimalnej historii. Wynik należy czytać jako odtworzenie eksperymentu, a nie nową walidację metody.
- **Ograniczenie metodyczne:** podział jest losowy, nie czasowy; B opisuje to w sekcji 4.5. Nie ma wycieku ceny ocenianego auta, ale nie jest to backtest „historia kończy się przed dniem oceny”.
- **Higiena:** brak sekretów, danych osobowych i prywatnych ścieżek; wyniki trafiają do `results/lab7`. Wniosek: brak uwag krytycznych; zmiana nie blokuje integracji.

## 4. Ocena danych, wyników i kodu (MrKabas)

### 4.1. Zakres i sposób odtworzenia Lab 4

Sprawdzono próbkę `data/processed/sample-clean.csv` (25 rekordów, 81 kolumn, SHA256 `E587E282D0A2F5D449F0330338033C9D074216A22718CF4199F0F5DA0D189A5B`). Odtworzono kontrakt z [eksperymentu](experiment.md): podziały 80/20 (20/5) i 70/30 (17/8), ziarno 42, `Ridge(alpha=1.0)` na `log1p(price_pln)`, metryki MAE, RMSE, R² i MAPE na teście.

Pomiar B wykonano na Pythonie 3.10.6, pandas 2.3.3, numpy 2.2.6 i scikit-learn 1.7.2 (pytest 9.2.0). Artefakt `ridge-used-v1` zapisano w scikit-learn 1.9.1, dlatego przy T-07 pojawia się `InconsistentVersionWarning`; prognoza i przedział są zgodne z dokumentacją, a różnice względem Lab 4 mieszczą się w tolerancji. Wynik nie zależy od wersji biblioteki w zakresie większym niż 0,01 PLN na tej próbce.

Dla każdego przypadku testowego wywołano rzeczywisty interfejs projektu `src.method.forecast(history, vehicle)`. CLI i API nie przyjmują historii i korzystają z artefaktu pełnego zbioru, dlatego do porównania z Lab 4 użyto interfejsu metody; sam CLI jest pokryty testem T-07. Historia zawiera wyłącznie wiersze treningowe z tego samego podziału — bieżący wiersz i pozostałe wiersze testowe nie wchodzą do uczenia, a `price_pln` nie jest przekazywana jako cecha pojazdu. Wyniki jednostkowe są w [`results/lab7/analytical-observations.csv`](../results/lab7/analytical-observations.csv), a podsumowanie kontroli w [`results/lab7/quality-summary.json`](../results/lab7/quality-summary.json). Skrypt odtwarzający to [`scripts/compare_lab4_quality.py`](../scripts/compare_lab4_quality.py).

Dopasowanie wyników do Lab 4 wykonano po `id`, dacie `created_at` i `row_index`, a nie po pozycji wiersza w pliku. Dla 80/20 dopasowano 5/5 przypadków, a dla 70/30 8/8. Kontrola wykazała 0 braków i 0 duplikatów kluczy `(split, evaluation_date, id)`.

### 4.2. Wynik kontroli jakości danych

| Kontrola | Wynik | Dowód |
|---|---|---|
| Kontrole jakości próbki | 10 PASS, 0 FAIL | `python scripts/quality_checks.py data/processed/sample-clean.csv` |
| Walidacja loadera | `Wynik: PASS`, 25 rekordów i 81 kolumn | `python -m src.data_loader data/processed/sample-clean.csv` |
| Test integracyjny T-07–T-09 | 3 passed; T-07 daje 70 726,95 PLN i przedział 53 916,84–87 537,07 PLN; T-08 i T-09 nie tworzą pliku wyniku | `python -m pytest tests/test_integration.py -q` |
| Braki w kolumnach wymaganych przez model | 0 | `results/lab7/quality-summary.json`, pole `missing_values` |
| Duplikaty `id` w próbce | 0 | `quality_checks.py` i `quality-summary.json` |
| Duplikaty kluczy w wyniku | 0 | `quality-summary.json`, pole `output_duplicate_keys` |
| Zakres dat `created_at` | 2026-10-23 – 2026-11-02 | `data/processed/sample-clean.csv` |
| Prognozy dodatnie i skończone | wszystkie 13 przypadków | `analytical-observations.csv`; `forecast` odrzuca wartości niedodatnie |

### 4.3. Miara z Lab 4 a obecna wersja

Tolerancja dla tej samej próbki, podziału, ziarna i `alpha` wynosi **0,01 PLN** dla prognozy i metryk w PLN oraz 0,0001 dla R² i 0,01 p.p. dla MAPE. Porównanie obejmuje zaokrąglenia zapisane w plikach Lab 4.

| Podział | Metoda | MAE [PLN] Lab 4 | MAE [PLN] Lab 7 | Różnica MAE [PLN] | RMSE [PLN] Lab 4 → Lab 7 | R² Lab 4 → Lab 7 | MAPE [%] Lab 4 → Lab 7 |
|---|---|---:|---:|---:|---|---|---|
| 80/20 | Ridge | 39 530,62 | 39 530,62 | +0,0032 | 65 989,83 → 65 989,83 | 0,9569 → 0,9569 | 33,35 → 33,35 |
| 70/30 | Ridge | 20 386,01 | 20 386,01 | −0,0049 | 30 384,92 → 30 384,92 | 0,9864 → 0,9864 | 25,84 → 25,84 |

Maksymalna różnica pojedynczej prognozy wyniosła 0,0050 PLN dla 80/20 i 0,0049 PLN dla 70/30, więc wszystkie przypadki mieszczą się w tolerancji. Różnice nie przekraczają progu, dlatego nie ma podstaw do szukania zmiany filtrów, jednostek ani parametrów.

### 4.4. Wyjaśnienie różnic i kontrola wycieku informacji

- **Zaokrąglenia:** Lab 4 zapisuje prognozy, błędy i metryki z dokładnością do 2 miejsc po przecinku, a R² do 4 miejsc. Różnice rzędu 0,005 PLN to wyłącznie efekt zaokrąglenia, nie inna metoda.
- **Parametry:** ziarno 42, `alpha=1.0`, podział `train_test_split` i zestaw cech są identyczne. Nie zmieniano filtra `new_used = Używane` ani jednostek (PLN, km, cm³, KM).
- **Brak wycieku celu:** `forecast` dopasowuje preprocessing i model wyłącznie na `history`; `price_pln` bieżącego auta nie jest przekazywana, a test `test_forecast_does_not_use_target_from_vehicle` potwierdza brak wpływu ceny z obiektu pojazdu.
- **Brak danych z przyszłości w rozumieniu Lab 4:** bieżący i pozostałe wiersze testowe nie wchodzą do historii. Próbka jest jednak jedną migawką, a Lab 4 stosuje losowy, a nie czasowy podział, więc część wierszy treningowych ma późniejszy `created_at` niż oceniany przypadek. Nie jest to wyciek ceny ocenianego auta, ale nie jest to też backtest czasowy. Przy 25 rekordach ścisły backtest czasowy nie jest możliwy: najwcześniejszy przypadek testowy ma tylko jeden wcześniejszy wiersz w próbce, a `src.method.forecast` wymaga co najmniej 20 wierszy historii. Ograniczenie opisano w sekcji 4.5.
- **Osobny artefakt produkcyjny:** model `ridge-used-v1` z `models/price-ridge.joblib` jest uczony na pełnym zbiorze `Używane`, który zawiera także te 13 ogłoszeń. Użycie go do oceny tych przypadków byłoby wyciekiem, dlatego porównanie jakości wykonano przez `forecast` na historii z podziału Lab 4. Metryki pełnego zbioru (MAE 14 274,89 PLN, RMSE 38 889,94 PLN, R² 0,8426, MAPE 24,32%) dotyczą innego, 30 555-wierszowego testu i nie są bezpośrednio porównywalne z próbką 25 rekordów.

### 4.5. Ograniczenia próbki i zakres wniosku

- 25 rekordów i 5 lub 8 obserwacji testowych: pojedynczy błąd mocno zmienia MAE, RMSE, R² i MAPE; wynik jest orientacyjny.
- Jedna migawka z 2026-11-01 (daty `created_at` obejmują 2026-10-23 – 2026-11-02) i ceny ofertowe, a nie transakcyjne. Brak historii cen i drugiej migawki uniemożliwia ocenę zmian w czasie.
- Losowy podział Lab 4 nie jest podziałem czasowym. Odtworzenie jest wierne kontraktowi, ale nie zastępuje backtestu „historia kończy się przed dniem oceny”.
- Baseline z fallbackiem `make+model → make → globalna mediana` jest czuły na pary i marki niewystępujące w train; przy 20 wierszach wiele par ma jedną obserwację.

### 4.6. Przegląd zmiany od `kollekka` (B4)

**Przeglądana zmiana:** `src/data_loader.py` — walidacja danych wejściowych (`load_dataset`, `validate_dataset`, funkcje `_check_*`) z [PR #14](https://github.com/kollekka/Marabuty/pull/14), autor `kollekka` (Adrian Świeca). Pełny przegląd z linkiem do komentarza: [komentarz w PR #14](https://github.com/kollekka/Marabuty/pull/14#issuecomment-7261626885). Zadanie B1–B5 jest w [PR #19](https://github.com/kollekka/Marabuty/pull/19).

| Kryterium | Ustalenie |
|---|---|
| Nazwy i podział funkcji | Brak zastrzeżeń. `DataValidationError`, `load_dataset`, `validate_dataset` i prywatne `_check_*` mają jednoznaczne nazwy; każda funkcja wykonuje jedną kontrolę. |
| Obsługa błędów | Brak pliku, kolumny, typy, `NaN`, zakresy, kategorie, duplikaty `id` i daty kończą się `DataValidationError` (`ValueError`); loader nie imputuje i nie zwraca ceny `0`. Uwaga: szeroki `except Exception` w `load_dataset` może ukryć błąd programisty jako błąd danych. |
| Zgodność z metodą | Loader wymaga `MODEL_FEATURES` + `price_pln`, nie używa ceny jako cechy i nie zmienia podziału ani parametrów Ridge z [eksperymentu](experiment.md). |
| Spójność nazw | `src/data_loader.py` ma własną kopię `MODEL_FEATURES`; obecnie jest zgodna z `app/runtime.py`, ale brak testu pilnującego tej równości. `ALLOWED_CATEGORIES["gearbox"]` dopuszcza `Półautomatyczna`, choć `app/schemas.py` ją odrzuca — komentarz w loaderze jest mylący. |
| Sekrety i higiena | Brak tokenów, haseł, danych osobowych, `.env` i plików tymczasowych. Duży CSV pozostaje poza repozytorium. |
| Testy | `python -m pytest tests/test_data_loader.py -q` → 12 passed; `python -m pytest -q` na branchu B → **82 passed**. |

**Werdykt:** brak blokad. Uwagi o szerokim `except Exception`, duplikacji `MODEL_FEATURES` i komentarzu przy `Półautomatyczna` są porządkowe i mogą trafić do osobnego zadania.

## 5. Statusy wymagań

| Wymaganie | Kryterium | Test lub pomiar | Status | Zakres oceny |
|---|---|---|---|---|
| R1 — czas wyceny (część `Hjartlos`) | mediana ≤ 2,0 s przez CLI | T-10, `results/lab7/timing.csv` | **spełnione** | jedna maszyna, Windows 11, Python 3.9.13, artefakt `ridge-used-v1`; CI ma inne środowisko |
| R1 — poprawność i dodatni wynik (część `kollekka`) | Dla poprawnych danych aplikacja zwraca orientacyjną cenę w PLN w kilka sekund | T-01: prognoza `10 932,13 PLN` dla znanej próbki; CLI zwraca prognozę i jednostkę; czas mierzy T-10; dowód: `tests/test_calculation.py`, `data/test/lab7-repro-cli.log` | **spełnione w zakresie A** — poprawność i dodatni wynik; limit czasu poza zakresem A | próbka 25 rekordów i lokalny artefakt; ocena nie dotyczy użyteczności w organizacji ani jakości rynkowej modelu |
| R2 — pokrycie przedziału | Każda prognoza ma dolną i górną granicę, a przedział zawiera prognozę punktową | `tests/test_integration.py` (T-07), `tests/test_model_integration.py`, [`docs/interval.md`](interval.md), `frontend/src/App.jsx`; manifest `interval_method=split_conformal_abs_residual`, `interval_coverage=0.8`; `results/lab6/training-metrics.json` | **spełnione** | CLI, API i formularz pokazują przedział; pokrycie empiryczne 0,802 przy nominalnym 0,8 na 30 555 wierszach testu; prototyp wymaga walidacji na skrajnych autach i nowych migawkach |
| R3 — reguła etykiety (część `kollekka`) | Aplikacja porównuje cenę ofertową z prognozą i wyświetla `below_estimate` / `around_estimate` / `above_estimate` | Testy API dla trzech etykiet i CLI `around_estimate`; dowód: `tests/test_api.py`, `tests/test_main.py`, `data/test/lab7-repro-cli.log` | **spełnione w zakresie API/CLI** — logika porównania; prezentacja w React poza zakresem A | formularz React nie jest testowany przez A; ocena dotyczy reguły i odpowiedzi API/CLI |
| R4 — ranking cech | Raport i aplikacja pokazują ranking ważności cech oraz wykres dla co najmniej trzech metod | [`docs/feature-importance.md`](feature-importance.md); `results/feature-importance/otomoto-2026-11-01/20261129T191402Z-4bfd5281/feature_importance.csv`, `model_comparison.csv`, `feature_importance.png` | **spełnione** | Porównano Ridge, las losowy i HistGradientBoosting; ranking i wykres są w raporcie; formularz React nie ma widoku rankingu; pełny zbiór `Używane`, jeden run; ważność zależna od modelu, nie przyczynowa |
| R5 — walidacja i komunikaty (część `kollekka`) | Formularz pokazuje błąd walidacji, API zwraca 422, a poprawne dane dają prognozę | T-03/T-04/T-05: `ValueError` dla za krótkiej/pustej historii i złego pola; CLI kod 1 bez pliku; API 400/422/503/500; dowód: `tests/test_calculation.py`, `tests/test_main.py`, `tests/test_api.py`, `tests/test_training_validation.py` | **spełnione dla udokumentowanych błędów** — walidacja i komunikaty; JSON z BOM to osobna luka [#20](https://github.com/kollekka/Marabuty/issues/20), poza udokumentowanym wejściem | próbka i lokalny artefakt; formularz React poza zakresem A; luka BOM dotyczy wejścia z PowerShell 5.1 |
| R6 — jakość względem eksperymentu | Model ma lepsze MAE, RMSE i R² niż baseline oraz MAPE ≤ ok. 15% | `results/lab4/comparison.csv`; `results/lab7/analytical-observations.csv`; `results/lab7/quality-summary.json`; `results/lab6/training-metrics.json` | **niespełnione** | 80/20: MAE 39 530,62 vs 185 699,90 PLN, RMSE 65 989,83 vs 350 138,20 PLN, R² 0,9569 vs −0,2127, MAPE 33,35% > 15%. 70/30: MAE 20 386,01 vs 135 692,44 PLN, RMSE 30 384,92 vs 280 966,13 PLN, R² 0,9864 vs −0,1587, MAPE 25,84% > 15%. Pełny zbiór: MAPE 24,32% > 15%. Warunki MAE/RMSE/R² spełnione, próg MAPE nie |

Uwaga: ocena R1/R3/R5 dotyczy próbki i lokalnego artefaktu, a nie użyteczności w organizacji ani jakości rynkowej modelu. R6 (jakość prognozy i MAPE) ocenia `MrKabas`; A nie zmienia tego statusu na podstawie samych testów funkcjonalnych.

## 6. Sprawdzenie dokumentacji (kollekka)

Sprawdzenie wykonano 2026-11-29 na wersji `b0a6fb0`. Projekt skopiowano do nowego katalogu tymczasowego bez `.git`, `.venv`, `__pycache__`, `.pytest_cache` i bez lokalnego pełnego CSV. Utworzono nowe `.venv` i zainstalowano `requirements.txt`; nie korzystano z podpowiedzi autora dokumentacji.

| Krok | Polecenie | Oczekiwany wynik | Otrzymany wynik | Brakujący element |
|---|---|---|---|---|
| Instalacja | `python -m venv .venv` i `pip install -r requirements.txt` | Instalacja bez błędu | Kod 0 | — |
| Poprawna operacja | `python -m src.main --input data/test/forecast-request.json --output results/lab7/forecast-repro.json` | Kod 0, JSON z prognozą, przedziałem, `PLN` i wersjami | Kod 0; `70 112,82 PLN`, przedział `53 302,70–86 922,94 PLN`, `around_estimate`, `ridge-used-v1` | — |
| Błędne dane | To samo polecenie z żądaniem bez pola `model` (UTF-8 bez BOM) | Kod 1, komunikat o brakującym polu, brak pliku wyniku | Kod 1; `Niepoprawne dane wejściowe: model: Field required`; brak pliku | — |
| Instrukcja użytkownika | Otwarcie `docs/user-guide.md` | Osobny przewodnik: dane wejściowe, krok po kroku, interpretacja, błędy | W chwili sprawdzenia A plik nie istniał; po scaleniu C plik `docs/user-guide.md` istnieje (89 linii) | Luka C3 zamknięta po merge; treść przewodnika wymaga krótkiego powtórzenia kroku na finalnym `main` |

Pierwszy brakujący element w chwili sprawdzania A: `docs/user-guide.md` (C3). Po scaleniu zmian C plik istnieje, więc luka jest zamknięta; pozostaje powtórzyć krok otwarcia i przejścia przez przewodnik na finalnym `main`. A nie zmieniał kodu C.

Dodatkowa uwaga z odtworzenia: plik JSON zapisany przez PowerShell 5.1 z BOM jest odrzucany przez CLI komunikatem o BOM, mimo poprawnej treści. To nie jest błąd udokumentowanego wejścia (plik z repozytorium nie ma BOM), ale realna pułapka użytkownika. Zgłoszenie: [#20](https://github.com/kollekka/Marabuty/issues/20); nie zmieniano kodu C w tej gałęzi.

Dowód: `data/test/lab7-repro-cli.log` (bez prywatnych ścieżek).

## 7. Znane błędy i ograniczenia

### Kontrola mutacyjna A3

Nie wykryto usterki produkcyjnej w logice `forecast`. Wykonano kontrolowaną zmianę warunku `len(history) < min_rows` na `len(history) <= min_rows` w `src/method.py`, aby sprawdzić, czy test T-01 wykryje przesunięcie granicy minimalnej historii.

| Element | Wynik |
|---|---|
| Oczekiwanie dla poprawnego kodu | PASS, prognoza `10 932,13 PLN` |
| Wynik po mutacji | FAIL: `ValueError: Za krótka historia: 20 wierszy, wymagane co najmniej 20` |
| Dowód | `data/test/lab7-mutation-t01.log` |
| Cofnięcie | `git checkout -- src/method.py`; ponowne uruchomienie: 7 passed |
| Issue | [#18](https://github.com/kollekka/Marabuty/issues/18) — ćwiczenie kontroli mutacyjnej, bez zmian produkcyjnych |
| Test regresyjny | T-02: dokładnie 20 wierszy jest akceptowane; T-02 został dodany w A4 |

### Ograniczenia oceny A

- T-01 odtwarza ręczny rachunek z `docs/experiment.md` na próbce 25 rekordów. Nie jest to dowód jakości modelu na pełnym rynku; jakość R6 ocenia B.
- Czas odpowiedzi API/CLI mierzy C; A sprawdza poprawność i obsługę błędów, a nie limit czasu.
- Testy nie sprawdzają formularza React ani pełnego przepływu HTTP; to zakres B (test integracyjny) i C (automatyzacja/pomiar).
- Pełny zbiór `data/processed/full-2026-11-01.csv` jest lokalny i nie jest używany w testach A; testy A działają na `sample-clean.csv` i `tmp_path`.
- Kontrola mutacyjna jest dowodem czułości testu, a nie dowodem braku innych błędów.

### Ograniczenia pomiaru C i testów

- Pomiar T-10 dotyczy jednej maszyny i jednego artefaktu; mediana może się różnić na innym sprzęcie i w CI. Nie jest benchmarkiem całego API ani gwarancją czasu w środowisku produkcyjnym.
- CLI uruchamia osobny proces Pythona, więc pomiar obejmuje start interpretera i wczytanie modelu. To celowo szerszy zakres niż samo `predict`.
- Workflow GitHub Actions działa; pierwszy przebieg ujawnił różnicę SHA256 próbki między Windows i Linux, którą naprawiono w `.gitattributes`. Kolejny przebieg zakończył się sukcesem.
- Pomiar czasu nie jest wykonywany w workflow; CI sprawdza testy i instalację, a T-10 jest osobnym pomiarem lokalnym.
- Testy nie zastępują oceny użyteczności w rzeczywistych warunkach; wymagania bez dowodu pozostają „niesprawdzone”.
