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
| T-02 | R5 — granica minimalnej historii | `history` = 19 wierszy, `min_rows=20` | `ValueError` z komunikatem zawierającym „Za krótka historia”; żadna cena nie jest zwracana | Kontrakt `MIN_HISTORY_ROWS = 20` w `src/method.py` i zasada „brak danych to błąd, nie zero” z `docs/architecture.md` |
| T-03 | R5 — pusta historia | `history` = 0 wierszy | `ValueError` z komunikatem zawierającym „Historia jest pusta”; brak ceny zastępczej | `docs/architecture.md` — brak danych kończy żądanie błędem, nie pozorną prognozą `0` |
| T-04 | R5 — tekst zamiast liczby w pojeździe | `vehicle["year"] = "abc"` | `ValueError` z komunikatem „Pole 'year' musi być liczbą” | Kontrakt wejścia `year: integer` w `docs/architecture.md` i `docs/implementation.md` |
| T-05 | R5 — wartość poza zakresem | `vehicle["year"] = 1949` | `ValueError` z komunikatem o zakresie `1950-2027` | Zakres `year` 1950–2027 w `docs/architecture.md` |
| T-06 | R1/R5 — ochrona istniejącego wyniku CLI | Istniejący plik wyjściowy `forecast.json` i poprawne wejście, bez `--force` | Kod wyjścia 1, plik wynikowy pozostaje bez zmian, nie powstaje nowy wynik | README i `docs/implementation.md`: CLI nie nadpisuje wyniku bez `--force`; błąd nie tworzy pliku |

### Dziennik uruchomień

| Data | Commit | Środowisko | ID | Wynik | Czas | Dowód |
|---|---|---|---|---|---|---|
| 2026-11-29 | `b0a6fb0` | Windows 11, Python 3.13.5, pytest 9.2.0 | T-01–T-06 | PASS | do uzupełnienia po A2 | `results/lab7/pytest-01.xml`, log `data/test/lab7-tests.log` |


## 3. Pomiar niefunkcjonalny (C)

[Do uzupełnienia przez osobę C.]

## 4. Ocena danych, wyników i kodu (B)

[Do uzupełnienia przez osobę B.]

## 5. Statusy wymagań

[Każda osoba uzupełnia wiersze przypisanych wymagań; A: R1, R3, R5.]

## 6. Sprawdzenie dokumentacji (A)

[Do uzupełnienia w A5.]

## 7. Znane błędy i ograniczenia

[Do uzupełnienia w A3/A6.]
