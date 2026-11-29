# Przegląd PR #14 — `kollekka`

**Autor przeglądu:** `MrKabas`
**Data:** 2026-11-29
**Zakres:** PR [#14](https://github.com/kollekka/Marabuty/pull/14), diff `e697605^1..e697605^2`: walidacja danych, pełny zbiór, integracja `POST /predict` z artefaktem i kalibratorem.
**Status PR:** zmergowany do `main` 2026-11-29. Przegląd jest retrospektywny; nie zmieniałem kodu aplikacji.

## 1. Czy zachowanie spełnia kryteria odbioru?

| Issue | Kryterium | Wynik | Dowód |
|---|---|---|---|
| #13 | Loader sprawdza brak pliku, brak kolumny, tekst zamiast liczby, `NaN`, wartość poza zakresem, duplikat `id` i niepoprawną datę. | spełnione | `src/data_loader.py`, `tests/test_data_loader.py`; testy przechodzą. |
| #13 | Błędy to `DataValidationError` dziedziczący po `ValueError`; loader nie podstawia zer ani median. | spełnione | Klasa `DataValidationError(ValueError)`; brak imputacji w loaderze; testy błędnych wejść. |
| #13 | Poprawna próbka przechodzi walidację, a CLI kończy się kodem 0. | spełnione | `test_loads_valid_processed_sample`; próbka 25 rekordów i 81 kolumn, `Wynik: PASS`. |
| #6 | Pełny zbiór ma 228 318 rekordów i 81 kolumn, przechodzi 10/10 kontroli jakości. | spełnione | Uruchomienie `scripts/quality_checks.py` na obecnym pliku: 10 PASS, 0 FAIL, kod 0, 228 318 rekordów i 81 kolumn. |
| #6 | SHA256 i `data_version` są udokumentowane; duży plik jest lokalny i nie nadpisuje wyników Lab 3–4. | spełnione w zakresie PR | `docs/processing.md` podaje SHA256 i `otomoto-2026-11-01`; `.gitignore` obejmuje `data/processed/full-*.csv`; plik nie jest w diffie. |
| #2 | Poprawne żądanie zwraca 200 z prognozą, przedziałem, etykietą i wersjami. | spełnione | `tests/test_model_integration.py` na prawdziwym artefakcie; prognoza dodatnia, przedział zawiera prognozę, etykieta `around_estimate`. |
| #2 | Brak modelu/kalibratora lub zła kolejność cech daje 503, a błąd predykcji 500; nigdy cena 0. | spełnione | `app/runtime.py`, `app/main.py`; testy 503 dla braku kalibratora i złej kolejności cech; odpowiedź 503 nie zawiera `estimated_price_pln`. |
| #2 | Test integracyjny używa prawdziwego artefaktu; uruchomienie API jest udokumentowane. | spełnione | `models/price-ridge.joblib`, `models/manifest.json`, README i `docs/implementation.md`. |

Testy całego projektu na obecnym branchu: `python -m pytest -q` → **55 passed**, kod 0. W opisie PR podano 34 passed dla stanu sprzed późniejszych zmian; nie traktuję tej różnicy jako wady PR.

## 2. Czy błędy są obsłużone?

- **Dane:** `DataValidationError` dziedziczy po `ValueError`, komunikaty zawierają nazwę kolumny i liczbę problemów. Loader przerywa walidację zamiast uzupełniać braki. Testy pokrywają brak pliku, brak kolumny, tekst, `NaN`, cenę ujemną, datę poza oknem i duplikat `id`.
- **API:** `400 invalid_json`, `422 invalid_vehicle_input`, `503 model_not_ready`, `500 prediction_failed`. Brak artefaktu nie jest zamieniany na prognozę `0`; test 503 sprawdza brak pola `estimated_price_pln`.
- **Trening:** brak wymaganej kolumny lub artefaktu kończy skrypt kodem różnym od zera; zapis nie nadpisuje istniejącego modelu bez `--force`.
- **Uwaga:** `load_dataset` opakowuje szeroki `Exception` w `DataValidationError`. Dla CLI jest to czytelne, ale utrudnia odróżnienie błędu danych od błędu programisty. Nie blokuje odbioru; ewentualne zawężenie wyjątków to osobne zadanie.

## 3. Czy w zmianie nie ma sekretów ani zbędnych plików?

- **Sekrety:** brak `.env`, tokenów, haseł i kluczy API w diffie. `.env.example` zawiera tylko nazwę `MODEL_DIR` i informację, że `.env` jest ignorowany. Logi w `data/test/` zawierają ścieżki, liczby rekordów i metryki, bez danych uwierzytelniających.
- **`.venv` i `__pycache__`:** diff PR #14 nie dodaje `.venv`, `__pycache__` ani `.pytest_cache`; `.gitignore` je obejmuje. W drzewie repozytorium nadal są jednak śledzone pliki `app/__pycache__/*.pyc` i `tests/__pycache__/*.pyc` z wcześniejszego commita `ea8479b`. To problem higieny, ale nie regresja tego PR; zalecam osobne `git rm -r --cached app/__pycache__ tests/__pycache__`.
- **Duże pliki:** pełny CSV (ok. 90 MB) nie jest w diffie i jest ignorowany. `models/price-ridge.joblib` (24 879 B) jest celowym artefaktem, a `models/manifest.json` i `results/lab6/training-metrics.json` są małe i potrzebne do odtworzenia wyniku.
- **Logi:** `data/test/*.log` to dowody uruchomień, a nie pliki runtime. Są małe (do ok. 3 KB) i nie zawierają sekretów; można je zostawić jako ślad weryfikacji.

## Uwagi końcowe

1. **H1 — śledzone `__pycache__` (poza diffem PR):** usunąć cache z indeksu osobnym commitem; nie wpływa to na działanie kodu.
2. **H2 — lokalny plik pełny ma inny SHA256 niż opis w PR:** obecny `data/processed/full-2026-11-01.csv` ma SHA256 `AEE8C19F…D13F`, a dokumentacja podaje `383ACA4D…9ED55`. Plik jest ignorowany i mógł zostać ponownie wygenerowany po zmergowaniu PR; przy odbiorze warto ustalić jedną wersję pliku. Nie jest to wada diffu, bo plik nie jest commitowany.
3. **H3 — `source_file` w manifeście ma ścieżkę Windows:** `data\\processed\\...` utrudnia przenośność, ale nie wpływa na predykcję. Ewentualna normalizacja to zadanie porządkowe.

**Werdykt:** PR #14 spełnia kryteria odbioru #13, #6 i #2 w zakresie, w jakim zostały sprawdzone. Błędy są obsłużone, a w diffie nie ma sekretów ani dodanych plików środowiska. Nie widzę blokad; merge był uzasadniony. H1–H3 są uwagami porządkowymi, a nie błędami funkcjonalnymi.
