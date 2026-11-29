# Testowanie i ocena rezultatów (Lab 7)

Dokument zbiera kontrakt testów, plan przypadków, dziennik uruchomień, pomiar niefunkcjonalny, ocenę wyników i statusy wymagań. Sekcje 1–2 oraz 6–7 prowadzi osoba A, sekcję 3 osoba C, a sekcję 4 osoba B. Tabelę statusów wymagań każda osoba uzupełnia tylko dla przypisanych jej wymagań.

## 1. Zakres i wersje

### Kontrakt testów

| Ustalenie | Wartość |
|---|---|
| Sprawdzany commit i gałąź bazowa | `b0a6fb0` (`main`), gałąź pracy `feature/lab7-tests` |
| Próbka testowa | `data/processed/sample-clean.csv`, 25 rekordów i 81 kolumn, SHA256 `E587E282D0A2F5D449F0330338033C9D074216A22718CF4199F0F5DA0D189A5B`; pełny zbiór lokalny `data/processed/full-2026-11-01.csv` (228 318 rekordów, `data_version = otomoto-2026-11-01`) |
| Artefakt modelu | `models/price-ridge.joblib` i `models/manifest.json`, `model_version = ridge-used-v1` |
| Środowisko | Windows 11 (NT 10.0.26200), Python 3.13.5, pandas 3.1.0, numpy 2.5.4, scikit-learn 1.9.1, fastapi 0.162.2, pydantic 2.14.3, joblib 1.6.0, pytest 9.2.0, matplotlib 3.11.2 |
| Wymagania i właściciele oceny | R1: A (poprawność i dodatni wynik; czas dodatkowo C), R2: B (pokrycie przedziału), R3: A (reguła etykiety), R4: B (ranking cech), R5: A (walidacja i komunikaty), R6: B (jakość względem Lab 4 i MAPE) |
| Zakresy ID testów | A: T-01–T-06, B: T-07–T-09, C: T-10–T-12 |
| Pliki testów | A: `tests/test_calculation.py`, B: `tests/test_integration.py`, C: `scripts/benchmark.py` |
| Polecenie uruchomienia | `python -m pytest tests -v --junitxml=results/lab7/pytest-01.xml` |
| Kryterium jakości z Lab 4 | Ridge 80/20: MAE = 39 530,62 PLN, RMSE = 65 989,83 PLN, R² = 0,9569, MAPE = 33,35%; tolerancja różnicy MAE 0,01 PLN dla tej samej próbki i podziału |
| Kryterium niefunkcjonalne | Czas pojedynczej wyceny przez CLI (`python -m src.main`) z gotowym artefaktem: mediana ≤ 2,0 s, co najmniej 5 powtórzeń po rozgrzewce; zakres pomiaru bez instalacji i bez treningu modelu |
| Zależności testowe | `requirements-dev.txt` prowadzi C; A używa już zadeklarowanych pytest, pandas, numpy, scikit-learn, pydantic, fastapi |
| Zasady danych | Testy działają na kopiach lub w `tmp_path`; nie modyfikują `data/raw/`, `data/processed/` ani `results/` poza jawnie zapisywanymi dowodami Lab 7. W logach nie ma sekretów, danych osobowych ani prywatnych ścieżek. |

Wymagania R1–R6 pochodzą z [problemu](problem.md), a kontrakt funkcji i artefaktu z [architektury](architecture.md) oraz [eksperymentu](experiment.md).

## 2. Plan przypadków i dziennik uruchomień (A)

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


## 3. Pomiar niefunkcjonalny (C)

[Do uzupełnienia przez osobę C.]

## 4. Ocena danych, wyników i kodu (B)

[Do uzupełnienia przez osobę B.]

## 5. Statusy wymagań

Tabela obejmuje wymagania przypisane osobie A: R1, R3 i R5. Wiersze R2, R4 i R6 uzupełniają B i C zgodnie z kontraktem.

| Wymaganie | Kryterium | Test lub pomiar | Status i zakres oceny | Dowód |
|---|---|---|---|---|
| R1 | Dla poprawnych danych aplikacja zwraca orientacyjną cenę w PLN w kilka sekund | T-01: prognoza `10 932,13 PLN` dla znanej próbki; CLI zwraca prognozę i jednostkę; czas mierzy C | **spełnione w zakresie A** — poprawność i dodatni wynik; limit czasu poza zakresem A | `tests/test_calculation.py::test_t01...`, `data/test/lab7-repro-cli.log` |
| R3 | Aplikacja porównuje cenę ofertową z prognozą i wyświetla `below_estimate` / `around_estimate` / `above_estimate` | Testy API dla trzech etykiet i CLI `around_estimate`; formularz React nie jest testowany przez A | **spełnione w zakresie API/CLI** — logika porównania; prezentacja w React poza zakresem A | `tests/test_api.py`, `tests/test_main.py`, `data/test/lab7-repro-cli.log` |
| R5 | Formularz pokazuje błąd walidacji, API zwraca 422, a poprawne dane dają prognozę | T-03/T-04/T-05: `ValueError` dla za krótkiej/pustej historii i złego pola; CLI kod 1 bez pliku; API 400/422/503/500 | **spełnione dla udokumentowanych błędów** — walidacja i komunikaty; JSON z BOM to osobna luka [#20](https://github.com/kollekka/Marabuty/issues/20), poza udokumentowanym wejściem | `tests/test_calculation.py`, `tests/test_main.py`, `tests/test_api.py`, `tests/test_training_validation.py` |

Uwaga: ocena R1/R3/R5 dotyczy próbki i lokalnego artefaktu, a nie użyteczności w organizacji ani jakości rynkowej modelu. R6 (jakość prognozy i MAPE) ocenia B; A nie zmienia tego statusu na podstawie samych testów funkcjonalnych.

## 6. Sprawdzenie dokumentacji (A)

Sprawdzenie wykonano 2026-11-29 na wersji `b0a6fb0`. Projekt skopiowano do nowego katalogu tymczasowego bez `.git`, `.venv`, `__pycache__`, `.pytest_cache` i bez lokalnego pełnego CSV. Utworzono nowe `.venv` i zainstalowano `requirements.txt`; nie korzystano z podpowiedzi autora dokumentacji.

| Krok | Polecenie | Oczekiwany wynik | Otrzymany wynik | Brakujący element |
|---|---|---|---|---|
| Instalacja | `python -m venv .venv` i `pip install -r requirements.txt` | Instalacja bez błędu | Kod 0 | — |
| Poprawna operacja | `python -m src.main --input data/test/forecast-request.json --output results/lab7/forecast-repro.json` | Kod 0, JSON z prognozą, przedziałem, `PLN` i wersjami | Kod 0; `70 112,82 PLN`, przedział `53 302,70–86 922,94 PLN`, `around_estimate`, `ridge-used-v1` | — |
| Błędne dane | To samo polecenie z żądaniem bez pola `model` (UTF-8 bez BOM) | Kod 1, komunikat o brakującym polu, brak pliku wyniku | Kod 1; `Niepoprawne dane wejściowe: model: Field required`; brak pliku | — |
| Instrukcja użytkownika | Otwarcie `docs/user-guide.md` | Osobny przewodnik: dane wejściowe, krok po kroku, interpretacja, błędy | Plik nie istnieje | `docs/user-guide.md` — zadanie C3; README i `--help` wystarczają do uruchomienia, ale nie zastępują instrukcji użytkowej |

Pierwszy brakujący element: `docs/user-guide.md` (C3). Nie powtórzono kroku po poprawce, bo plik należy do osoby C; po jego dodaniu należy powtórzyć sprawdzenie zgodnie z planem.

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

