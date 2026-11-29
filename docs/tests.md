# Testowanie i ocena rezultatów

Dokument zbiera kontrakt testów, plan przypadków, dziennik uruchomień, pomiar niefunkcjonalny, ocenę wyników i statusy wymagań. Sekcje 1–2 oraz 6–7 prowadzi `kollekka` (Adrian Świeca), sekcję 3 `Hjartlos` (Bartłomiej Taper), a sekcję 4 `MrKabas` (Kacper Stopa). Tabelę statusów wymagań każda osoba uzupełnia tylko dla przypisanych jej wymagań.

## 1. Zakres i wersje

### Kontrakt testów

| Ustalenie | Wartość |
|---|---|
| Sprawdzany commit i gałąź bazowa | `e9c54ae` (`main`) |
| Próbka testowa | `data/processed/sample-clean.csv`, 25 rekordów i 81 kolumn, SHA256 `E587E282D0A2F5D449F0330338033C9D074216A22718CF4199F0F5DA0D189A5B`; pełny zbiór lokalny `data/processed/full-2026-11-01.csv` (228 318 rekordów, `data_version = otomoto-2026-11-01`) |
| Artefakt modelu | `models/price-ridge.joblib` i `models/manifest.json`, `model_version = ridge-used-v1` |
| Środowisko pomiaru C | Windows 11 (NT 10.0.26200), Python 3.9.13, pandas 2.3.3, scikit-learn 1.6.1, fastapi 0.128.8, pytest 8.4.2; CI: Ubuntu, Python 3.13 |
| Wymagania i właściciele oceny | R1: `kollekka` (poprawność i dodatni wynik); czas dodatkowo `Hjartlos`; R2: `MrKabas` (pokrycie przedziału); R3: `kollekka` (reguła etykiety); R4: `MrKabas` (ranking cech); R5: `kollekka` (walidacja i komunikaty); R6: `MrKabas` (jakość względem eksperymentu bazowego i MAPE) |
| Zakresy ID testów | `kollekka`: T-01–T-06, `MrKabas`: T-07–T-09, `Hjartlos`: T-10–T-12 |
| Pliki testów | `kollekka`: `tests/test_calculation.py`, `MrKabas`: `tests/test_integration.py`, `Hjartlos`: `scripts/benchmark.py` |
| Polecenie uruchomienia | `python -m pytest tests -v --junitxml=results/lab7/pytest.xml` |
| Kryterium jakości z eksperymentu bazowego | Ridge 80/20: MAE = 39 530,62 PLN, RMSE = 65 989,83 PLN, R² = 0,9569, MAPE = 33,35%; tolerancja różnicy MAE 0,01 PLN dla tej samej próbki i podziału |
| Kryterium niefunkcjonalne | Czas pojedynczej wyceny przez CLI (`python -m src.main`) z gotowym artefaktem: mediana ≤ 2,0 s, co najmniej 5 powtórzeń po rozgrzewce; zakres pomiaru bez instalacji i bez treningu modelu |
| Zależności testowe | `requirements-dev.txt` prowadzi `Hjartlos`; testy korzystają z pytest, pandas, numpy, scikit-learn, pydantic, fastapi |
| Zasady danych | Testy działają na kopiach lub w `tmp_path`; nie modyfikują `data/raw/`, `data/processed/` ani `results/` poza jawnie zapisywanymi dowodami. W logach nie ma sekretów, danych osobowych ani prywatnych ścieżek. |

Wymagania R1–R6 pochodzą z [problemu](problem.md), a kontrakt funkcji i artefaktu z [architektury](architecture.md) oraz [eksperymentu](experiment.md).

## 2. Plan przypadków i dziennik uruchomień

Sekcję prowadzi `kollekka` (Adrian Świeca); przypadki T-01–T-06 i dziennik uruchomień uzupełnia w ramach własnej zmiany.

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

## 4. Ocena danych, wyników i kodu

Sekcję prowadzi `MrKabas` (Kacper Stopa); T-07–T-09, porównanie jakości i przegląd zmiany od `kollekka` uzupełnia w ramach własnej zmiany.

## 5. Statusy wymagań

| Wymaganie | Kryterium | Test lub pomiar | Status | Zakres oceny |
|---|---|---|---|---|
| R1 — czas wyceny (część `Hjartlos`) | mediana ≤ 2,0 s przez CLI | T-10, `results/lab7/timing.csv` | **spełnione** | jedna maszyna, Windows 11, Python 3.9.13, artefakt `ridge-used-v1`; CI ma inne środowisko |
| R1 — poprawność i dodatni wynik | dodatnia prognoza, poprawny przedział | T-01–T-06, T-10 | do uzupełnienia przez `kollekka` | — |
| R2 — pokrycie przedziału | zgodne z kontraktem | T-07–T-09 | do uzupełnienia przez `MrKabas` | — |
| R3 — reguła etykiety | `below/around/above` zgodnie z granicami | T-01–T-06 | do uzupełnienia przez `kollekka` | — |
| R4 — ranking cech | trzy metody i ranking | T-07–T-09 | do uzupełnienia przez `MrKabas` | — |
| R5 — walidacja i komunikaty | brak ceny 0, czytelne błędy | T-01–T-06 | do uzupełnienia przez `kollekka` | — |
| R6 — jakość względem eksperymentu | MAE/RMSE/R²/MAPE i tolerancja | T-07–T-09 | do uzupełnienia przez `MrKabas` | — |

## 6. Sprawdzenie dokumentacji

Sekcję prowadzi `kollekka` (Adrian Świeca); sprawdzenie README i [przewodnika użytkownika](user-guide.md) w nowym katalogu uzupełnia w ramach własnej zmiany.

## 7. Znane błędy i ograniczenia

- Pomiar T-10 dotyczy jednej maszyny i jednego artefaktu; mediana może się różnić na innym sprzęcie i w CI. Nie jest benchmarkiem całego API ani gwarancją czasu w środowisku produkcyjnym.
- CLI uruchamia osobny proces Pythona, więc pomiar obejmuje start interpretera i wczytanie modelu. To celowo szerszy zakres niż samo `predict`.
- Workflow GitHub Actions działa; pierwszy przebieg ujawnił różnicę SHA256 próbki między Windows i Linux, którą naprawiono w `.gitattributes`. Kolejny przebieg zakończył się sukcesem.
- Pomiar czasu nie jest wykonywany w workflow; CI sprawdza testy i instalację, a T-10 jest osobnym pomiarem lokalnym.
- Testy nie zastępują oceny użyteczności w rzeczywistych warunkach; wymagania bez dowodu pozostają „niesprawdzone”.
