# Architektura wyceny samochodów używanych

## Zakres i granice systemu

Projekt jest aplikacją webową: użytkownik korzysta z formularza React, a backend FastAPI udostępnia prognozę przez `POST /predict`. API, walidacja żądania, formularz React oraz artefakt modelu z kalibratorem przedziału są zaimplementowane. Gdy artefakt jest nieobecny lub niezgodny z kontraktem, poprawne żądanie nadal otrzymuje `503 model_not_ready`.

Otomoto/OLX jest źródłem migawki danych wykorzystywanej offline. Aplikacja nie odpytuje portalu podczas wyceny. Własny system obejmuje interfejs webowy, walidację żądania, usługę predykcji, artefakt modelu oraz odpowiedź API. Baza danych i historia pojedynczych wycen nie należą do zakresu MVP.

Model danych jest opisany osobno: [model logiczny](data-model.md), [model fizyczny — schemat plików](data-model-physical.md) i [kod ERD](diagrams/data-model-erd.mmd). ERD jest logiczny, nie jest schematem bazy.

| Element | Status | Odpowiedzialność |
|---|---|---|
| `scripts/prepare_data.py` | istnieje — Lab 3 | Czyści CSV, filtruje niepoprawne rekordy, ujednolica typy i zapisuje plik przetworzony. |
| `scripts/quality_checks.py` | istnieje — Lab 3 | Sprawdza plik przetworzony: wymagane kolumny, typy, zakresy, format daty, klucze i flagi. Nie sprawdza ciągłości ani kolejności chronologicznej. |
| `scripts/compare_methods.py` i `results/runs/` | istnieją - Lab 4/5 | Porównują baseline z Ridge na podziale train/test i zapisują metryki, obserwacje oraz `run.json` w unikalnym katalogu runu. Historyczny `results/lab4/` pozostaje bez zmian. Skrypt nie zapisuje modelu do późniejszej predykcji. |
| `scripts/validate_files.py` | istnieje - Lab 5 | Sprawdza manifest, `run.json`, `comparison.csv`, `observations.csv` i `sample-clean.csv`: pola, typy, zakresy, klucze, daty, SHA256 i skończoność. Nie zastępuje walidatora danych treningowych #7. |
| `scripts/train_model.py` i `models/` | istnieją — model produkcyjny | Trenuje LightGBM na pełnym przetworzonym zbiorze tylko dla `new_used = Używane`, kalibruje przedział i zapisuje `models/price-lightgbm.joblib`, `models/manifest.json` oraz `results/production/training-metrics.json`. |
| `src/data_loader.py` | istnieje - Lab 6 | Wczytuje i waliduje przetworzony CSV przed treningiem: brak pliku/kolumny, wartości nieliczbowe, `NaN`, zakresy, duplikaty `id` i daty. Nie imputuje. |
| `scripts/validate_training_data.py` | istnieje - #7 | Waliduje dokładny zestaw `MODEL_FEATURES` + `price_pln`, braki, zakresy, skończoność, `new_used = Używane`, daty i opcjonalną chronologię. Jest wywoływany przez `scripts/train_model.py` przed treningiem. |
| `app/main.py`, `app/schemas.py` | istnieją - Lab 5 | `POST /predict`, walidacja pól, porównanie ceny z przedziałem oraz odpowiedzi 400/422/500/503. Sukces wymaga zgodnego artefaktu modelu. |
| `src/main.py` | istnieje - Lab 6, C | CLI eksportu pojedynczej wyceny do JSON: ten sam kontrakt wejścia co API, wynik z parametrami, jednostką, metodą i wersjami; ochrona przed nadpisaniem. |
| `app/runtime.py` | istnieje — kontrakt integracyjny | Wczytuje i sprawdza artefakt joblib/manifest oraz wykonuje predykcję punktową i żąda przedziału od kalibratora. Zgodny artefakt `lgbm-used-v1` jest dostępny. |
| Formularz React | istnieje — `frontend/`, #3 | Zbiera dane auta i cenę oferty, pokazuje prognozę, przedział oraz ocenę ceny; podpowiada wartości pól i obsługuje błędy API. |

Pełny eksport `data/full-2026-11-01.csv` ma 233 040 rekordów. `data/processed/sample-clean.csv` ma 25 rekordów i służy do testów technicznych. Pełny plik przetworzony `data/processed/full-2026-11-01.csv` ma 228 318 rekordów i 81 kolumn, ale pozostaje lokalnie (ok. 90 MB) i nie jest wersjonowany; SHA256 i polecenia odtworzenia są w [przetwarzaniu](processing.md). Artefakt `models/price-lightgbm.joblib` jest wytrenowany na pełnym zbiorze `Używane` (203 698 rekordów), a nie na próbce 25 rekordów.

## UC-01 — uzyskanie wyceny i ocena ceny oferty

| Element | Opis |
|---|---|
| Cel i wymaganie | Kupujący lub sprzedający chce poznać orientacyjną cenę używanego samochodu i ocenić, czy cena z ogłoszenia jest poniżej, w granicach czy powyżej prognozowanego przedziału. Spełnia cel R1 i R3; przedział z R2 jest potrzebny do jednoznacznej interpretacji „w okolicach”. |
| Wejście | Parametry pojazdu: `make`, `model`, `year`, `mileage_km`; opcjonalnie `engine_cc`, `engine_power_km`, `fuel_type`, `gearbox`, `transmission`, `body_type`, `region`; opcjonalne flagi `damaged`, `registered_pl`, `first_owner`, `no_accident`, `service_aso`, `imported`; `asking_price_pln` — cena ofertowa w PLN. |
| Warunek rozpoczęcia | Dostępny i zgodny ze schematem artefakt modelu wytrenowanego na pełnym zbiorze używanych aut oraz skalibrowany przedział niepewności. Użytkownik przekazuje poprawne parametry i dodatnią cenę ofertową. |
| Przebieg | React wysyła żądanie JSON do `POST /predict` → FastAPI waliduje składnię i typy → usługa predykcji przygotowuje cechy i wylicza cenę → moduł przedziału wyznacza granice niepewności → moduł porównania zestawia `asking_price_pln` z przedziałem → API zwraca wynik. |
| Wynik | Prognozowana cena (`estimated_price_pln`), przedział (`prediction_interval_pln.lower`, `prediction_interval_pln.upper`), ocena `below_estimate` / `around_estimate` / `above_estimate`, waluta PLN, identyfikator metody oraz wersje modelu i danych. |
| Brak danych | Brak lub niepoprawna wartość wymaganego pola kończy żądanie błędem `422`; system nie wylicza ani nie pokazuje pozornej prognozy `0`. Brak lub niezgodność modelu albo brak kalibratora kończy żądanie błędem `503`. |
| Kryterium odbioru | Dla poprawnego żądania API w czasie zgodnym z R1 zwraca skończoną dodatnią prognozę i granice przedziału w PLN, a ocena jest zgodna z porównaniem ceny ofertowej z przedziałem. Niepoprawne żądanie zwraca opis błędu bez prognozy. Test znanej próbki daje wynik odtwarzalny dla tej samej wersji artefaktu. |

### Reguła R3

Ocena ceny wynika z przedziału R2:

- `asking_price_pln < lower_pln` → `below_estimate`;
- `lower_pln <= asking_price_pln <= upper_pln` → `around_estimate`;
- `asking_price_pln > upper_pln` → `above_estimate`.

Przedział jest wyznaczany metodą Mondrian split conformal w skali `log1p` (`split_conformal_mondrian_log_price_band`, `app/interval.py`) z nominalnym pokryciem 0,8. Na zbiorze testowym 30 555 rekordów pokrycie empiryczne wyniosło 0,806, a mediana szerokości przedziału 17 686,08 PLN. Model `lgbm-used-v1` na pełnym zbiorze `Używane` osiągnął na teście MAE 8 857,86 PLN, RMSE 26 909,78 PLN, R² 0,9246 i MAPE 14,66%, czyli spełnia próg ok. 15% z R6. Szczegóły pokrycia w pasmach ceny opisuje [docs/interval.md](interval.md).

## Odpowiedzialności modułów

| Moduł | Status | Odpowiedzialność i błędy |
|---|---|---|
| Formularz React | istnieje — `frontend/` | Zbiera parametry auta i cenę oferty; pokazuje odpowiedź lub komunikat walidacji/API. Nie oblicza prognozy. |
| FastAPI `POST /predict` | istnieje — artefakt dostępny | Weryfikuje JSON/Pydantic, wywołuje runtime, mapuje błędy na HTTP i nie zwraca ceny zastępczej. |
| Walidator `PredictRequest` | istnieje | Sprawdza wymagane pola, typy, zakresy, dodatkowe pola i cenę ofertową. Flagi stanu i historii są opcjonalne; `null` oznacza „nie wiem” i jest zamieniane na 0. |
| `PredictionRuntime.from_files` | istnieje — kontrakt artefaktu | Wczytuje pipeline i manifest; sprawdza wymagane pola manifestu, `scope="Używane"`, `target_transform="log1p"`, dokładną kolejność `features`, niepuste identyfikatory, `interval_coverage` w `(0,1)` oraz obecność pipeline'u i kalibratora. Nie wymaga `schema_version`, `trained_at` ani typów cech — to metadane opcjonalne. Brak lub niezgodność oznacza `model_not_ready`. |
| `PredictionRuntime.predict` | istnieje — artefakt dostępny | Wykonuje pipeline `log1p`/`expm1`, pobiera granice od kalibratora i sprawdza skończoność oraz kolejność granic. Nie sprawdza kolejności dat. |
| `MondrianLogConformalCalibrator` (`app/interval.py`) | istnieje | Udostępnia `predict_interval(point_prediction_pln, feature_frame)` i zwraca dodatnie granice zawierające prognozę. Osobny kwantyl reszt w log-space dla pięciu pasm prognozowanej ceny. |
| `scripts/train_model.py`, `src/production_model.py` | istnieją — offline | Budują model LightGBM, dzielą dane na train/kalibrację/test, liczą metryki i zapisują artefakt oraz manifest bez nadpisywania bez `--force`. Ridge pozostaje modelem odniesienia w `src/model.py`. |
| `src/data_loader.py` | istnieje — offline | Waliduje schemat, typy, zakresy, `id` i daty przetworzonego CSV; błąd to `DataValidationError` (`ValueError`). Nie imputuje braków. |
| Porównanie ceny z przedziałem | istnieje w endpointcie | Mapuje cenę ofertową na `below_estimate`, `around_estimate` lub `above_estimate`. |
| `prepare_data.py`, `quality_checks.py` | istnieją — offline | Przygotowują i kontrolują zbiory treningowe. Obecna kontrola `created_at` sprawdza format ISO 8601, nie ciągłość ani sortowanie chronologiczne. |
| `compare_methods.py` | istnieje — offline | Ewaluacja baseline/Ridge z losowym podziałem train/test; nie jest endpointem ani modułem prognozującym dla użytkownika. |

UC-01 dotyczy pojedynczego samochodu, nie szeregu czasowego, więc nie wymaga ciągłości ani kolejności dat. Jeśli późniejszy trening będzie korzystał z podziału czasowego lub wielu migawek, kontrolę zakresów i porządku dat należy dodać do walidatora danych treningowych, a nie do predyktora.

## Kontrakt interfejsu

### Żądanie

`POST /predict`, `Content-Type: application/json`.

| Pole | Typ | Jednostka / reguła |
|---|---|---|
| `make` | string | Wymagane, niepuste. |
| `model` | string | Wymagane, niepuste. |
| `year` | integer | Wymagane; rok produkcji 1950–2027 dla migawki 2026. |
| `mileage_km` | integer | Wymagane; km, 0–2 000 000. |
| `engine_cc` | integer lub null | Opcjonalne; cm³, gdy podano 500–8 000. |
| `engine_power_km` | integer lub null | Opcjonalne; KM, gdy podano 20–2 000. |
| `fuel_type` | string lub null | Opcjonalne; nazwa kategorii ze schematu danych. |
| `gearbox` | string lub null | Opcjonalne; wyłącznie `Manualna` lub `Automatyczna` zgodnie ze słownikiem danych. `Półautomatyczna` jest odrzucana przez walidator, bo nie występuje w migawce. |
| `transmission` | string lub null | Opcjonalne; nazwa kategorii napędu ze schematu danych. |
| `body_type` | string lub null | Opcjonalne; nazwa kategorii nadwozia. |
| `region` | string lub null | Opcjonalne; województwo. |
| `damaged` | boolean lub null | Opcjonalne; ogłoszenie deklaruje uszkodzenie. |
| `registered_pl` | boolean lub null | Opcjonalne; auto zarejestrowane w Polsce. |
| `first_owner` | boolean lub null | Opcjonalne; pierwszy właściciel. |
| `no_accident` | boolean lub null | Opcjonalne; bezwypadkowy. |
| `service_aso` | boolean lub null | Opcjonalne; serwisowany w ASO. |
| `imported` | boolean lub null | Opcjonalne; importowany. |
| `asking_price_pln` | number | Wymagane dla R3; cena ofertowa 1 000–5 000 000 PLN. |

Zakres modelu jest ograniczony do aut `Używane`; klient nie może wybrać `Nowość`. Brakujące opcjonalne cechy są przekazywane jako braki do modelu, a flagi `null` są zamieniane na 0. Wartości `transmission` są normalizowane do postaci z danych. Kategorie spoza słownika są obsługiwane przez mapę kategorii modelu, ale niepoprawny typ lub zakres powoduje błąd walidacji.

Zakresy w tabeli dotyczą danych **po czyszczeniu** (`prepare_data.py`), a nie surowej migawki. W surowym eksporcie mogą wystąpić starsze roczniki i niższe ceny; walidator API odrzuca je zgodnie z kontraktem po filtrze. To samo ograniczenie dotyczy `quality_checks.py`.

### Sukces i błędy

Przykładowa odpowiedź HTTP 200:

```json
{
  "estimated_price_pln": 71547.45,
  "prediction_interval_pln": {"lower": 61257.85, "upper": 83565.38},
  "asking_price_pln": 64000.0,
  "comparison": "around_estimate",
  "currency": "PLN",
  "method": "lightgbm_log_target",
  "model_version": "lgbm-used-v1",
  "data_version": "otomoto-2026-11-01"
}
```

Przykładowe błędy: `400 invalid_json` dla niepoprawnej składni JSON; `422 invalid_vehicle_input` dla braku, typu lub zakresu pola; `503 model_not_ready` dla brakującego, niezgodnego lub niekompletnego artefaktu; `500 prediction_failed` dla nieskończonego, nieliczbowego lub niedodatniego wyniku. Odpowiedź błędu zawiera `error` i opis pola/przyczyny, ale nie zawiera ceny.

## Model danych i zapis fizyczny

| Obiekt | Pola / znaczenie | Zapis |
|---|---|---|
| `PredictRequest` | Cechy auta zgodne z tabelą żądania, opcjonalne flagi stanu i historii oraz `asking_price_pln`. | JSON żądania HTTP; pojedyncza obserwacja wejściowa. |
| `PredictResponse` | `estimated_price_pln`, granice przedziału, `asking_price_pln`, etykieta R3, waluta, metoda i wersje artefaktów. | JSON odpowiedzi HTTP; nie jest zapisywany jako historia w MVP. |
| `ModelBundle` | Wytrenowany model LightGBM z mapą kategorii oraz kalibrator przedziału. | `models/price-lightgbm.joblib` (wersja `lgbm-used-v1`, ok. 6,6 MB). |
| `ModelManifest` | `model_version`, `data_version`, `method`, `target_transform="log1p"`, uporządkowana lista `features`, `scope="Używane"`, `interval_method`, `interval_coverage`. Opcjonalne metadane: `trained_at`, `training_rows`, `input_sha256`, `source_file`, `snapshot_date`, `row_count`, `column_count`, `best_iteration`, `seed`, `metrics`. | `models/manifest.json`. |
| Wyniki ewaluacji | Metryki baseline/Ridge i obserwacje testowe Lab 4, metryki treningu modelu produkcyjnego oraz `run.json` z wersją danych. | `results/lab4/`, `results/production/training-metrics.json` i `results/runs/<data_version>/<run_id>/`; nie są wynikami użytkownika ani historią wycen. |

Kontrakt artefaktu dla API: plik joblib zawiera mapę z obiektami `pipeline` i `interval_calibrator`. `pipeline.predict(feature_frame)` zwraca prognozę w skali `log1p(price_pln)`; API przekształca ją przez `expm1`. Kalibrator udostępnia `predict_interval(point_prediction_pln, feature_frame) -> (lower_pln, upper_pln)`. Manifest zawiera wymagane przez runtime pola: `model_version`, `data_version`, `method`, `target_transform="log1p"`, `features`, `scope="Używane"`, `interval_method` i `interval_coverage` w `(0,1)`. Brak któregokolwiek z nich oznacza `503 model_not_ready`. Pola `schema_version`, `trained_at`, `training_rows`, `input_sha256`, `source_file`, `snapshot_date`, `row_count`, `column_count` i `code_commit` są opcjonalne; obecny runtime ich nie wymaga (#11).

Pola cech w modelu muszą zachować nazwy ze słownika i **kolejność `MODEL_FEATURES`** z `app/features.py`: `year`, `mileage_km`, `engine_cc`, `engine_power_km`, `damaged`, `registered_pl`, `first_owner`, `no_accident`, `service_aso`, `imported`, `make`, `model`, `fuel_type`, `gearbox`, `transmission`, `body_type`, `region`. Kolejność jest częścią kontraktu, bo runtime porównuje listę z manifestem. `price_pln` jest celem uczenia; dla żądania R3 oddzielna nazwa `asking_price_pln` zapobiega pomyleniu ceny oferty z celem modelu.

## Diagram granic i przepływu danych

Diagram jest edytowalny jako Mermaid w tym pliku. Prostokąt oznacza własne rozwiązanie; Otomoto jest wyłącznie źródłem danych offline.

```mermaid
flowchart LR
    User["Kupujący / sprzedający"]
    Otomoto["Otomoto / OLX<br/>źródło migawek"]

    subgraph Offline["Własny system — przygotowanie i ewaluacja offline"]
        Raw["data/full-2026-11-01.csv"]
        Prep["prepare_data.py<br/>ISTNIEJE"]
        Checks["quality_checks.py<br/>ISTNIEJE"]
        Clean["data/processed/*.csv"]
        Compare["compare_methods.py<br/>ISTNIEJE"]
        Runs["results/runs/&lt;data_version&gt;/&lt;run_id&gt;/<br/>run.json + CSV<br/>ISTNIEJE"]
        Train["Trening pełnego modelu<br/>ISTNIEJE"]
        Bundle["price-lightgbm.joblib<br/>manifest.json<br/>ISTNIEJE"]
        Raw -->|"CSV: ogłoszenia źródłowe"| Prep
        Prep -->|"CSV: rekordy przetworzone"| Checks
        Checks -->|"CSV po PASS"| Clean
        Clean -->|"CSV do ewaluacji"| Compare
        Compare -->|"metryki, błędy i run.json"| Runs
        Clean -->|"pełne dane tylko Używane"| Train
        Train -->|"pipeline + metadane wersji"| Bundle
    end

    subgraph Web["Własny system — aplikacja webowa, ISTNIEJE"]
        UI["React: formularz i wynik"]
        API["FastAPI: POST /predict"]
        Validator["Walidator PredictRequest"]
        Runtime["PredictionRuntime"]
        Estimator["LightGBMPriceModel<br/>ISTNIEJE"]
        Interval["MondrianLogConformalCalibrator<br/>ISTNIEJE"]
        Comparator["Porównanie ceny<br/>w endpointcie"]
        UI -->|"JSON: parametry auta + asking_price_pln"| API
        API -->|"żądanie"| Validator
        Validator -->|"poprawne cechy i flagi"| Runtime
        Bundle -->|"joblib + manifest"| Runtime
        Runtime -->|"cechy modelu"| Estimator
        Estimator -->|"prognoza punktowa"| Interval
        Interval -->|"przedział"| Runtime
        Runtime -->|"prognoza, przedział, wersje"| API
        API -->|"asking_price_pln + przedział"| Comparator
        Comparator -->|"etykieta R3"| API
        API -->|"JSON: prognoza albo błąd HTTP"| UI
    end

    Otomoto -.->|"eksport migawki; poza runtime"| Raw
    User -->|"parametry auta i cena oferty"| UI
    UI -->|"wycena i ocena oferty"| User
```

## Przepływ i sekwencja

### Diagram sekwencji UC-01

Źródło: [`docs/diagrams/sequence.mmd`](diagrams/sequence.mmd).

```mermaid
sequenceDiagram
    autonumber
    actor U as Użytkownik
    participant UI as Formularz React
    participant API as FastAPI POST /predict
    participant V as Walidator PredictRequest
    participant R as PredictionRuntime
    participant M as LightGBM + MondrianCalibrator
    participant C as Porównanie ceny (main.py)
    participant FS as Magazyn plików (wariant poza MVP)

    Note over R: Runtime jest tworzony leniwie przy pierwszym żądaniu (get_prediction_runtime).
    Note over FS: Wariant hipotetyczny, nie istnieje w MVP.
    U->>UI: parametry auta + asking_price_pln
    UI->>API: POST /predict (JSON)
    API->>V: waliduj pola, typy i zakresy
    alt JSON niepoprawny
        API-->>UI: HTTP 400 invalid_json
        UI-->>U: komunikat o błędzie składni
    else dane niepoprawne
        V-->>API: invalid_vehicle_input
        API-->>UI: HTTP 422, błąd bez prognozy
        UI-->>U: komunikat o niepoprawnym polu
    else dane poprawne
        V-->>API: poprawne cechy
        API->>API: oddziel asking_price_pln od cech modelu
        API->>R: from_files(model_dir) — tylko pierwsze żądanie
        R->>R: wczytaj joblib + manifest i sprawdź kontrakt
        alt model lub kalibrator niedostępny
            R-->>API: ModelNotReady
            API-->>UI: HTTP 503 model_not_ready
            UI-->>U: informacja o niedostępnej wycenie
        else model gotowy
            API->>R: predict(vehicle_features)
            R->>M: predict(feature_frame)
            M-->>R: prognoza log1p(price_pln) + przedział
            R->>R: expm1 oraz kontrola finite i lower <= estimate <= upper
            alt wynik niepoprawny
                R-->>API: PredictionFailure
                API-->>UI: HTTP 500 prediction_failed
                UI-->>U: brak wyceny
            else wynik poprawny
                R-->>API: prognoza, przedział, wersje modelu i danych
                API->>C: porównaj asking_price_pln z przedziałem
                C-->>API: below_estimate / around_estimate / above_estimate
                API-->>UI: HTTP 200 JSON
                UI-->>U: cena, przedział i ocena oferty
            end
        end
    end
    Note over API: MVP nie zapisuje wyniku (ADR-001). HTTP 200 nie jest potwierdzeniem zapisu.
    opt Poza MVP: trwały zapis wyników
        API->>FS: zapisz wynik
        alt błąd zapisu
            FS-->>API: błąd zapisu
            API-->>UI: błąd zapisu, brak potwierdzenia
        end
    end
```

Komunikaty wymagające kontraktu interfejsu: `POST /predict` i pola żądania, normalizacja `transmission` oraz zamiana `null` w flagach na 0, pola odpowiedzi `estimated_price_pln`, `prediction_interval_pln`, `asking_price_pln`, `comparison`, `currency`, `method`, `model_version`, `data_version` oraz kody `400`, `422`, `503`, `500`. Zapis jest poza MVP (ADR-001); blok `opt` pokazuje wyłącznie wymaganą reakcję, gdyby historia wycen została dodana.

### Przepływ danych

Źródło: [`docs/diagrams/dataflow.mmd`](diagrams/dataflow.mmd). To schemat przepływu danych, a nie formalny DFD ani diagram sekwencji.

```mermaid
flowchart LR
    User["Użytkownik"]
    Otomoto["Otomoto / OLX<br/>źródło migawki"]

    subgraph Offline["Offline — przygotowanie danych i modelu"]
        Raw["data/full-2026-11-01.csv<br/>ISTNIEJE: 233 040 rekordów, 103 kolumny"]
        Prep["prepare_data.py<br/>ISTNIEJE"]
        Checks["quality_checks.py<br/>ISTNIEJE"]
        Clean["data/processed/*.csv<br/>ISTNIEJE: 25 rekordów; pełny plik ISTNIEJE"]
        Train["Trening pełnego modelu<br/>ISTNIEJE"]
        Bundle["price-lightgbm.joblib + manifest.json<br/>ISTNIEJE"]
        Compare["compare_methods.py<br/>ISTNIEJE"]
        Runs["results/runs/&lt;data_version&gt;/&lt;run_id&gt;/<br/>run.json + CSV<br/>ISTNIEJE"]
    end

    subgraph Online["Online — pojedyncza wycena w API"]
        UI["Formularz React<br/>ISTNIEJE"]
        API["FastAPI POST /predict<br/>ISTNIEJE"]
        Validator["Walidator PredictRequest<br/>ISTNIEJE"]
        Runtime["PredictionRuntime<br/>ISTNIEJE — czeka na artefakt"]
        Pipeline["LightGBMPriceModel<br/>ISTNIEJE"]
        Calibrator["MondrianLogConformalCalibrator<br/>ISTNIEJE"]
        Comparator["Porównanie ceny<br/>ISTNIEJE w endpointcie"]
        NoStore["Brak zapisu w MVP<br/>ADR-001"]
    end

    Otomoto -.->|"eksport CSV: 103 kolumny"| Raw
    Raw -->|"CSV: id, created_at, make, model, ..., price_pln, new_used"| Prep
    Prep -->|"CSV: 81 kolumn, 0 braków"| Checks
    Checks -->|"CSV po PASS"| Clean
    Clean -->|"CSV: tylko new_used=Używane"| Train
    Train -->|"joblib + JSON: manifest z wersjami i cechami"| Bundle
    Clean -->|"CSV: 25 rekordów, podział 80/20 lub 70/30"| Compare
    Compare -->|"CSV + run.json: data_version, created_at"| Runs
    User -->|"parametry auta i asking_price_pln"| UI
    UI -->|"JSON: parametry auta, flagi, asking_price_pln"| API
    API -->|"JSON"| Validator
    Validator -->|"poprawne cechy"| API
    API -->|"cechy + flagi"| Runtime
    Bundle -->|"joblib + manifest"| Runtime
    Runtime -->|"DataFrame cech"| Pipeline
    Pipeline -->|"prognoza punktowa w PLN"| Calibrator
    Calibrator -->|"lower_pln, upper_pln"| Runtime
    Runtime -->|"prognoza, przedział, wersje"| API
    API -->|"asking_price_pln + przedział"| Comparator
    Comparator -->|"below_estimate / around_estimate / above_estimate"| API
    API -->|"JSON: prognoza, przedział, etykieta, wersje"| UI
    UI -->|"cena, przedział i ocena oferty"| User
    API -.->|"brak zapisu"| NoStore
    Runs -.->|"raport ewaluacji i świeżości"| User
```

Formaty na strzałkach: CSV źródłowy ma 103 kolumny (`id`, `created_at`, `make`, `model`, ..., `price_pln`, `new_used`), plik po przetworzeniu ma 81 kolumn, a żądanie i odpowiedź API są w JSON. Próbka 25 rekordów nie ma braków w komórkach; w pełnym zbiorze brakujące wartości `gearbox` są uzupełniane kategorią `Nieznana` przed treningiem. Model jest trenowany wyłącznie na `new_used = "Używane"`.

Świeżość danych: odbiorca API poznaje datę migawki z `data_version` w odpowiedzi i manifeście (np. `otomoto-2026-11-01`), a wersję modelu z `model_version`. Data pliku źródłowego jest też w nazwie `full-2026-11-01.csv`. Nowe wyniki ewaluacji trafiają do `results/runs/<data_version>/<run_id>/`, gdzie `run.json` zawiera `data_version`, `created_at`, SHA256 wejścia i parametry runu. Ten sam `run.json` jest źródłem informacji o świeżości w [`docs/diagrams/dataflow.mmd`](diagrams/dataflow.mmd). Historyczne katalogi `results/lab4/` i `results/lab4/sensitivity/` również mają `run.json` dopisany retroaktywnie. Wynik treningu Lab 6 ma `data_version`, `input_sha256` i `trained_at` w manifeście oraz `results/lab6/training-metrics.json`.

### Zgłoszenia implementacyjne

Zgłoszenia dla elementów przetwarzania, modelu danych i walidacji. Pełny indeks z kryteriami odbioru znajduje się w [`docs/issues/data-model.md`](issues/data-model.md).

| Issue | Zakres | Osoba |
|---|---|---|
| [#6](https://github.com/kollekka/Marabuty/issues/6) | Pełny przetworzony zbiór i wersjonowanie migawki | kollekka (Adrian Świeca) |
| [#7](https://github.com/kollekka/Marabuty/issues/7) | Walidator danych treningowych | MrKabas (Kacper Stopa) |
| [#8](https://github.com/kollekka/Marabuty/issues/8) | Metadane świeżości i wersjonowanie wyników | MrKabas (Kacper Stopa) |
| [#9](https://github.com/kollekka/Marabuty/issues/9) | Przegląd UC-01 i kontraktu (F1–F6) | kollekka (Adrian Świeca) |
| [#11](https://github.com/kollekka/Marabuty/issues/11) | Walidacja manifestu i plików wynikowych | MrKabas (Kacper Stopa) |

Elementy już istniejące (`prepare_data.py`, `quality_checks.py`, `compare_methods.py`, `results/lab4/`, `app/main.py`, `app/schemas.py`, `app/runtime.py`, ADR-001) nie mają osobnych zgłoszeń. Trening, kalibrator, integracja API i formularz są już objęte zgłoszeniami #1–#5.

Przegląd pracy A (B4) i przegląd C5: [#9](https://github.com/kollekka/Marabuty/issues/9) oraz [`docs/reviews/uc-01.md`](reviews/uc-01.md). Zgłoszenia #10 i #12 zostały zamknięte jako duplikaty odpowiednio #8 i #9.

## Spójność z Lab 3–4 — przegląd A5

- Nazwy cech i jednostki w żądaniu pochodzą ze słownika danych: przebieg w km, pojemność w cm³, moc w KM, rok jako liczba całkowita. `price_pln` pozostaje celem, a wejściowa cena ofertowa ma osobną nazwę `asking_price_pln`.
- Ridge w `scripts/compare_methods.py` używa czterech cech liczbowych oraz `make`, `model`, `fuel_type`, `gearbox`, `transmission`, `body_type`, `new_used` i `region`. Nie używa `city`; architektura również go nie deklaruje jako wejścia UC-01.
- Zbiór i UC-01 są ograniczone do aut `Używane`. `scripts/train_model.py` jawnie filtruje `new_used = "Używane"` (203 698 rekordów), a `src/data_loader.py` odrzuca zbiór z innym zakresem przez `validate_training_frame`. Wyników Lab 4 z próbki nie należy przedstawiać jako wyniku modelu trenowanego tylko na autach używanych.
- Lab 4 zwraca prognozę punktową i nie zawiera kalibracji przedziału. Model produkcyjny dodaje skalibrowany przedział Mondrian split conformal; metodę, pokrycie nominalne 0,8 i wynik empiryczny 0,806 na pełnym zbiorze opisuje [`docs/interval.md`](interval.md).
- Wymaganie R4 mówi o co najmniej trzech porównanych metodach i rankingu cech; wyniki Lab 4 obejmują baseline i Ridge. Ranking dla Ridge, lasu losowego i HistGradientBoosting wraz z wykresem opisuje [`docs/feature-importance.md`](feature-importance.md), a wyniki znajdują się w `results/feature-importance/`.
- Obecne `quality_checks.py` sprawdza format `created_at`, nie ciągłość ani kolejność. Dla pojedynczego wejścia samochodu nie jest to potrzebne; ewentualna kontrola chronologii należy do walidacji danych treningowych.
- R5 jest zaimplementowane dla żądania: API zwraca 400/422 dla niepoprawnych danych, a dla poprawnego żądania i zgodnego artefaktu zwraca 200 z prognozą i przedziałem. Brak artefaktu nadal kończy się 503. `quality_checks.py` waliduje plik CSV, a `src/data_loader.py` robi to przed treningiem; nie zastępują walidacji żądania.
- Obsługa brakujących lub niepoprawnych danych użytkownika należy do walidatora API. Istniejące kontrole jakości dotyczą plików CSV i nie zastępują walidacji żądania.

## Przegląd C5 — co poprawiono

Pełny zapis przeglądu: [`docs/reviews/uc-01.md`](reviews/uc-01.md). Najważniejsze poprawki w tym dokumencie:

- ujednolicono nazwy `PredictRequest` / `PredictResponse` / `PredictionRuntime`; usunięto `VehicleInput`, `PredictionService`, `ModelBundleLoader` i `OfferComparator` jako osobne klasy;
- podano kanoniczną kolejność `MODEL_FEATURES` i wyjaśniono, że jest częścią kontraktu manifestu;
- rozdzielono wymagane pola manifestu od opcjonalnych metadanych (`schema_version`, `trained_at`, typy cech nie są wymagane przez runtime);
- opisano leniwe wczytywanie runtime przy pierwszym żądaniu, zgodnie z `app/main.py`;
- dopisano, że zakresy walidacji dotyczą danych po czyszczeniu, i usunięto `Półautomatyczna` z kontraktu API, bo wartość nie występuje w migawce;
- pozostawiono jawne ścieżki `400 invalid_json`, `422 invalid_vehicle_input`, `503 model_not_ready` i `500 prediction_failed` w sekwencji;
- potwierdzono, że UC-01 nie zapisuje wyniku i nie ma ścieżki błędu zapisu; ewentualny zapis wymaga osobnego kontraktu (ADR-001).
