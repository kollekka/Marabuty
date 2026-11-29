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

[Do uzupełnienia w A2.]

## 6. Użycie i odtworzenie

[Do uzupełnienia w A4 po utworzeniu taga.]

## 7. Ograniczenia i rozwój

[Do uzupełnienia w A2.]

## 8. Wkład zespołu i źródła

[Do uzupełnienia w A3.]

### 8.1. Osoba A — dane, walidacja, konfiguracja, raport i audyt

[Do uzupełnienia w A3.]

### 8.2. Osoba B — metoda, ocena, demonstracja i odbiór wersji

[Do uzupełnienia w A3.]

### 8.3. Osoba C — interfejs, integracja, automatyzacja, wydanie i wkład

[Do uzupełnienia w A3.]
