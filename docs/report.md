# Raport końcowy projektu Marabuty

Raport opisuje wynik prac zespołu nad orientacyjną wyceną używanych samochodów osobowych. Prezentowana wersja: `v1.0.0` (tag tworzony po zamrożeniu treści). Repozytorium: <https://github.com/kollekka/Marabuty>.

## 1. Problem i użytkownik

Głównym użytkownikiem jest osoba kupująca lub sprzedająca używany samochód osobowy w Polsce; dodatkowo małe komisy i handlarze. Użytkownik chce szybko ocenić, czy cena z ogłoszenia jest poniżej, w granicach czy powyżej orientacyjnej ceny rynkowej, i mieć punkt odniesienia do negocjacji. Problem, decyzja i wymagania R1–R6 są opisane w [opisie problemu](problem.md).

Zakres wymagań obejmuje: szybką prognozę ceny w PLN (R1), przedział niepewności (R2), etykietę oceny ceny ofertowej (R3), ranking ważności cech (R4), czytelną obsługę błędów (R5) oraz jakość prognozy lepszą od baseline i MAPE ≤ ok. 15% (R6). Ostateczne statusy i zakres oceny są w [testach](tests.md) i w rozdziale 5 tego raportu.

## 2. Zakres wykonany

Zrealizowany MVP to jeden przepływ UC-01: parametry auta i cena ofertowa → walidacja → prognoza ceny i przedział → etykieta oferty. Działają:

- przygotowanie danych (`scripts/prepare_data.py`) i kontrole jakości (`scripts/quality_checks.py`), walidacja danych treningowych (`src/data_loader.py`, `scripts/validate_training_data.py`),
- model Ridge na `log1p(price_pln)` trenowany na pełnym zbiorze aut `Używane` oraz artefakt `models/price-ridge.joblib` z manifestem,
- kalibrator przedziału split conformal (`app/interval.py`) i API `POST /predict` (`app/main.py`),
- formularz React (`frontend/`) oraz eksport pojedynczej wyceny do JSON przez CLI (`python -m src.main`),
- walidacja manifestu i plików wynikowych (`scripts/validate_files.py`), ranking ważności cech (`scripts/feature_importance.py`) i testy automatyczne (89 passed na wersji raportu),
- dokumentacja: [architektura](architecture.md), [model danych](data-model.md), [testy](tests.md), [przewodnik użytkownika](user-guide.md), [README](../README.md).

Czego nie ma w tej wersji:

- brak historii wycen i kont użytkowników — zapis pojedynczych wycen jest poza MVP zgodnie z [ADR-001](decisions/001-storage.md),
- brak prognozy zmian cen w czasie i cen transakcyjnych,
- formularz React nie pokazuje widoku rankingu ważności cech; ranking jest w raporcie [feature-importance](feature-importance.md),
- R6 nie jest spełnione w zakresie MAPE (rozdział 5),
- pełny przetworzony zbiór jest lokalny i nie jest wersjonowany; sposób odtworzenia opisuje [przetwarzanie](processing.md),
- otwarta jest luka wejścia JSON z BOM w CLI ([#20](https://github.com/kollekka/Marabuty/issues/20)).

## 3. Dane

Źródłem są publiczne ogłoszenia Otomoto.pl pozyskane własnym eksportem opartym na `MrKabas/Otomoto-Scraper` (MIT). Pełny eksport `data/full-2026-11-01.csv` ma 233 040 rekordów i 103 kolumny, a migawka pochodzi z 2026-11-01. Próbka techniczna `data/processed/sample-clean.csv` ma 25 rekordów i 81 kolumn i służy do testów, nie do wnioskowania o rynku. Pełny zbiór po przetworzeniu `data/processed/full-2026-11-01.csv` ma 228 318 rekordów i 81 kolumn; pozostaje lokalnie (ok. 90 MB) i ma SHA256 `383ACA4D448CB2E7B73EC54A7EF123D678E66F6C3B168A3EAE6498292DB9ED55`.

Ceny są ofertowe, nie transakcyjne. Zakres i braki opisują [ocena danych](data.md), [słownik danych](data-dictionary.md) oraz [przetwarzanie](processing.md). Dane osobowe sprzedawców nie są używane jako cechy i nie są publikowane.

## 4. Metoda i architektura

Metoda to regresja Ridge (`alpha=1.0`) na `log1p(price_pln)` z imputacją i one-hot encodingiem dopasowanym tylko na zbiorze treningowym. Baseline to mediana ceny dla pary `make`+`model`, z fallbackiem do mediany marki i mediany globalnej. Kontrakt eksperymentu, podział 80/20 i 70/30, ziarno 42, metryki MAE/RMSE/R²/MAPE oraz ręczny rachunek opisuje [eksperyment](experiment.md).

Model produkcyjny `ridge-used-v1` jest trenowany na pełnym zbiorze `Używane` (203 698 rekordów); dane podzielono na 142 588 wierszy treningowych, 30 555 kalibracyjnych i 30 555 testowych. Przedział jest wyznaczany metodą split conformal (`split_conformal_abs_residual`) z nominalnym pokryciem 0,8; szczegóły i ograniczenia są w [opisie przedziału](interval.md).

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

Ridge ma niższe MAE i RMSE oraz wyższe R² niż baseline w obu podziałach, ale MAPE 33,35% i 25,84% przekracza próg ok. 15%, więc **R6 jest niespełnione w zakresie MAPE**. Tolerancja odtworzenia Lab 7 wynosi 0,01 PLN; zmierzona różnica prognoz i metryk nie przekroczyła 0,0050 PLN. Źródła: [results/lab4/comparison.csv](../results/lab4/comparison.csv), [results/lab4/sensitivity/comparison.csv](../results/lab4/sensitivity/comparison.csv), [eksperyment](experiment.md), [testy](tests.md).

### 5.2. Model produkcyjny i przedział (pełny zbiór)

Model `ridge-used-v1`, dane `otomoto-2026-11-01`, 203 698 rekordów `Używane`, podział 142 588 / 30 555 / 30 555 (train/kalibracja/test). Na teście 30 555 wierszy: MAE 14 274,89 PLN, RMSE 38 889,94 PLN, R² 0,8426, MAPE 24,32%; pokrycie empiryczne przedziału 0,802 przy nominalnym 0,8, średnia szerokość 33 046,71 PLN. Pełny zbiór jest innym zbiorem testowym niż próbka 25 rekordów, więc metryk nie należy porównywać wprost. Źródła: [models/manifest.json](../models/manifest.json), [results/lab6/training-metrics.json](../results/lab6/training-metrics.json), [przedział](interval.md).

### 5.3. Testy, walidacja i wydajność

- `python -m pytest -q` na wersji raportu: **89 passed**, 23,27 s.
- Kontrola jakości próbki: 10 PASS, 0 FAIL; loader: `PASS`, 25 rekordów i 81 kolumn.
- T-01: prognoza `10 932,13 PLN` dla ręcznego rachunku Lab 4.
- CLI: poprawna próbka daje `70 112,82 PLN`, przedział `53 302,70–86 922,94 PLN`, `around_estimate`; błędne wejście daje kod 1 bez pliku.
- T-10: mediana czasu CLI **1,501 s** (5 powtórzeń, Windows 11, Python 3.9.13), limit 2,0 s — PASS. To pomiar jednej maszyny, nie gwarancja produkcyjna.
- Kontrola mutacyjna T-01/T-02: przesunięcie granicy minimalnej historii zostało wykryte, zmiana cofnięta.

Źródła: [testy](tests.md), [results/lab7/pytest.xml](../results/lab7/pytest.xml), [results/lab7/timing.csv](../results/lab7/timing.csv), [log odtworzenia CLI](../data/test/lab7-repro-cli.log).

### 5.4. Statusy wymagań

| Wymaganie | Kryterium | Dowód | Status i zakres |
|---|---|---|---|
| R1 | Szybka orientacyjna cena w PLN | T-01, T-10, CLI | **spełnione** — poprawność i dodatni wynik; mediana 1,501 s na jednej maszynie |
| R2 | Prognoza z dolną i górną granicą przedziału | API/CLI/formularz, manifest, `results/lab6` | **spełnione w prototypie** — pokrycie 0,802; wymaga walidacji na nowych migawkach i skrajnych autach |
| R3 | Etykieta `below/around/above` | `tests/test_api.py`, `tests/test_main.py` | **spełnione** — logika API/CLI; formularz React nie był testowany przez A |
| R4 | Ranking cech i wykres dla trzech metod | [feature-importance](feature-importance.md), `results/feature-importance/` | **spełnione w raporcie** — ranking i wykres; brak widoku w React; wynik zależny od modelu, nie przyczynowy |
| R5 | Czytelne błędy i brak ceny 0 | `tests/test_calculation.py`, `tests/test_api.py`, `tests/test_main.py`, `tests/test_training_validation.py` | **spełnione dla udokumentowanych błędów** — otwarta luka JSON z BOM ([#20](https://github.com/kollekka/Marabuty/issues/20)) |
| R6 | Lepsze MAE/RMSE/R² niż baseline i MAPE ≤ ok. 15% | `results/lab4/`, `results/lab7/analytical-observations.csv` | **niespełnione** — MAE/RMSE/R² lepsze, MAPE 33,35% (80/20), 25,84% (70/30), 24,32% (pełny zbiór) |

Statusy pochodzą z [testów](tests.md). „Spełnione w prototypie” nie oznacza potwierdzenia użyteczności w organizacji ani jakości rynkowej; takich badań nie wykonano.

### 5.5. Trzy najważniejsze stwierdzenia

| Stwierdzenie | Co je potwierdza | Czego nie wolno wywnioskować |
|---|---|---|
| Ridge poprawia MAE, RMSE i R² względem baseline na próbce Lab 4, ale nie osiąga MAPE ≤ 15%. | Tabele 80/20 i 70/30, pliki `results/lab4/`; R6 w [testach](tests.md) | Nie wolno twierdzić, że model jest wystarczająco dokładny dla użytkownika ani że próg 15% zostanie osiągnięty na rynku; próbka ma 25 rekordów i 5–8 obserwacji testowych. |
| Aplikacja realizuje UC-01 end-to-end: poprawny JSON daje prognozę, przedział i etykietę, a błąd daje kod ≠ 0 bez ceny 0. | 89 testów, T-01, T-07–T-09, T-10, log CLI | Nie wolno twierdzić, że interfejs jest gotowy produkcyjnie: brak testów użyteczności, formularz React nie był oceniany przez A, a wejście z BOM jest nieobsłużone (#20). |
| Wynik jest identyfikowalny przez `model_version`, `data_version` i SHA256 danych, a prezentowana wersja ma tag `v1.0.0`. | `models/manifest.json`, [przetwarzanie](processing.md), [testy](tests.md), tag/release | Nie wolno twierdzić, że dane są aktualne poza migawką 2026-11-01 ani że dostępne są ceny transakcyjne lub historia zmian cen. |

## 6. Użycie i odtworzenie

[Do uzupełnienia w A4 po utworzeniu taga.]

## 7. Ograniczenia i rozwój

- Jedna migawka z 2026-11-01 i ceny ofertowe, nie transakcyjne; brak historii cen i drugiej migawki uniemożliwia ocenę zmian w czasie.
- Próbka Lab 4 ma 25 rekordów i 5–8 obserwacji testowych; pojedynczy błąd mocno zmienia metryki. Pełny zbiór jest inny i nie zastępuje backtestu czasowego.
- MAPE 24,32–33,35% przekracza próg R6; brak potwierdzenia, że próg 15% jest osiągalny na tym rynku i tych cechach.
- Przedział split conformal jest wstępny; pokrycie 0,802 dotyczy jednego testu i nie gwarantuje pokrycia na skrajnych autach, nowych markach i przyszłych migawkach.
- Ranking cech jest zależny od modelu i jednego uruchomienia; nie jest wnioskiem przyczynowym. Formularz React nie pokazuje rankingu.
- Brak cen transakcyjnych, historii wycen i kont użytkowników; zapis wyników jest poza MVP (ADR-001).
- Pełny przetworzony CSV jest lokalny (ok. 90 MB) i nie jest wersjonowany; odtworzenie wymaga źródłowego eksportu.
- CLI nie czyta JSON z BOM ([#20](https://github.com/kollekka/Marabuty/issues/20)).
- Kierunki rozwoju: nowe migawki i podział czasowy, walidacja przedziału na nowych danych, obniżenie MAPE, widok rankingu w React, obsługa BOM, testy użyteczności z użytkownikami, ewentualne ceny transakcyjne po pozyskaniu wiarygodnego źródła.

## 8. Wkład zespołu i źródła

[Do uzupełnienia w A3.]

### 8.1. Osoba A — dane, walidacja, konfiguracja, raport i audyt

[Do uzupełnienia w A3.]

### 8.2. Osoba B — metoda, ocena, demonstracja i odbiór wersji

[Do uzupełnienia w A3.]

### 8.3. Osoba C — interfejs, integracja, automatyzacja, wydanie i wkład

[Do uzupełnienia w A3.]