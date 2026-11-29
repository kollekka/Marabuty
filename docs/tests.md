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

[Do uzupełnienia w A1.]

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
