# Prezentacja projektu Marabuty — scenariusz i przebieg demonstracji

## Kontrakt prezentacji

| Ustalenie | Wartość |
|---|---|
| Prezentowana wersja | tag **`v1.0.0`**; dokładny commit odczytuje `git rev-parse 'v1.0.0^{commit}'` |
| Temat | Orientacyjna wycena używanego samochodu z przedziałem niepewności i oceną ceny oferty |
| Odbiorca | osoba kupująca lub sprzedająca auto; projekt zaliczeniowy, nie usługa produkcyjna |
| Wejście demo | [`data/test/forecast-request.json`](../data/test/forecast-request.json) — Toyota Corolla, 2020, 65 000 km, 1 798 cm³, 122 KM, hybryda, automat, cena ofertowa 64 000 PLN |
| Polecenie demo | `python -m src.main --input data/test/forecast-request.json --output results/production/forecast.json` |
| Oczekiwany wynik | kod 0; prognoza **71 547,45 PLN**, przedział **61 257,85–83 565,38 PLN**, `around_estimate`, `currency = PLN`, `model_version = lgbm-used-v1`, `data_version = otomoto-2026-11-01` |
| Znaczenie wyniku | prognoza jest ceną **ofertową** w PLN; przedział jest orientacyjny i zawiera prognozę; cena 64 000 PLN mieści się w przedziale, więc oferta jest „w granicach prognozy” |
| Przypadek błędny | kopia wejścia bez pola `model`: [`data/test/forecast-request-bad.json`](../data/test/forecast-request-bad.json); polecenie z `--output results/lab8/demo-bad-02.json` |
| Oczekiwany błąd | kod 1; komunikat `ERROR: Niepoprawne dane wejściowe: model: Field required`; **brak pliku** `results/lab8/demo-bad-02.json` |
| Wariant awaryjny | [`results/production/forecast.json`](../results/production/forecast.json) — **zapisany wynik wcześniejszego wykonania** tego samego artefaktu i tego samego wejścia (`generated_at = 2026-12-06T20:55:34Z`). Oznaczyć jawnie: „to nie jest nowy przebieg”; nie podmieniać nim wyniku demo |
| Nowe nazwy wyników | `results/production/forecast.json` i `results/lab8/demo-bad-02.json`; CLI nie nadpisuje istniejących plików bez `--force`. W świeżym klonie tagu `demo-02.json` już istnieje, więc do odbioru użyj nowej nazwy, np. `results/odbior/demo-odbior.json`; nie używaj `--force` tylko po to, aby „przejść” demo. |
| 3 najważniejsze stwierdzenia | 1) LightGBM poprawia MAE/RMSE/R² względem baseline i osiąga MAPE 14,66% na pełnym zbiorze (dowód: `results/production/`, testy). 2) UC-01 działa end-to-end: poprawny JSON daje prognozę, przedział i etykietę, a błąd kod ≠ 0 bez ceny 0 (dowód: 90 testów, CLI; braki: BOM #20, brak testów użyteczności). 3) Wynik jest identyfikowalny przez `model_version`, `data_version` i SHA256, a wersja ma tag `v1.0.0` (dowód: manifest, processing; jedna migawka, brak cen transakcyjnych). |
| Limit wystąpienia | 7 minut łącznie z demo; pytania po prezentacji osobno |
| Podział slajdów | A: problem, dane, wnioski; B: działanie i demo; C: architektura, testy, wydanie, wkład |
| Zamrożenie treści | 70. minuta; po tym czasie zmieniamy tylko literówki i błędy merytoryczne |
| Wymagania z Lab 2 i statusy z Lab 7 | R1 spełnione (poprawność, mediana 1,257 s); R2 spełnione w prototypie (pokrycie 0,806); R3 spełnione (API/CLI); R4 spełnione w raporcie, brak widoku w React; R5 spełnione dla udokumentowanych błędów, luka BOM #20; R6 spełnione (MAPE 14,66%). Szczegóły: `docs/tests.md` i `docs/report.md` 5.4. |
| Źródło slajdów | [`docs/slides.md`](slides.md) i generator [`scripts/build_slides.py`](../scripts/build_slides.py); eksport `slides.pptx` / `slides.pdf` |

## Demonstracja krok po kroku

### 1. Poprawne wejście (45 s)

Plik wejściowy zawiera pełny kontrakt `POST /predict`: markę, model, rok, przebieg, pojemność, moc, paliwo, skrzynię, napęd, nadwozie, województwo i cenę ofertową. `new_used` ustawia serwer na `Używane`.

```powershell
python -m src.main --input data/test/forecast-request.json `
  --output results/production/forecast.json
```

W świeżym klonie tagu plik `results/production/forecast.json` jest już zapisany, więc CLI odmówi nadpisania. To oczekiwane zachowanie. Do odbioru lub kolejnej próby wybierz nową nazwę, np. `results/odbior/demo-odbior.json`; nie dodawaj `--force` tylko po to, by pokaz „przeszedł”.

Oczekiwany wynik na konsoli:

```text
INFO: Zapisano wynik: results\lab8\demo-02.json
INFO: Prognoza: 70112.82 PLN, przedział: 53302.70-86922.94 PLN, ocena: around_estimate
```

Wynik w pliku ma jednostkę `PLN` i wersje artefaktu. Prognoza **71 547,45 PLN** oznacza orientacyjną cenę ofertową auta. Przedział **61 257,85–83 565,38 PLN** oznacza zakres niepewności: przy nominalnym pokryciu 0,8 około 80% podobnych aut powinno mieścić się w takim przedziale. Etykieta **`around_estimate`** oznacza, że cena ofertowa 64 000 PLN jest wewnątrz przedziału. Formularz pokazuje zaokrąglenie do pełnych złotych (70 113 zł, 53 303–86 923 zł), dlatego na slajdzie trzeba podać obie reprezentacje.

Warto wskazać, że CLI **nie nadpisuje** istniejącego pliku. Ponowne uruchomienie bez `--force` kończy się komunikatem `Plik wyniku już istnieje` i kodem 1. To celowe: wynik demo nie może zniknąć pod nowym przebiegiem.

### 2. Przypadek błędny (30 s)

Kopia wejścia bez wymaganego pola `model`:

```powershell
python -m src.main --input data/test/forecast-request-bad.json `
  --output results/lab8/demo-bad-02.json
```

Oczekiwany wynik:

```text
ERROR: Niepoprawne dane wejściowe: model: Field required
```

Kod wyjścia **1**, plik `results/lab8/demo-bad-02.json` **nie powstaje**. To pokazuje zasadę „brak danych to błąd, nie cena 0”. Ten sam kontrakt egzekwuje API (HTTP 422) i formularz (komunikat przy polu).

### 3. Wariant awaryjny (15 s)

Jeśli demo na żywo nie zadziała, pokazujemy [`results/production/forecast.json`](../results/production/forecast.json) i mówimy wprost:

> To zapisany wynik wcześniejszego wykonania tego samego artefaktu, a nie nowy przebieg. Plik powstał 2026-12-06T20:55:34Z; prognoza 71 547,45 PLN, przedział 61 257,85–83 565,38 PLN, etykieta `around_estimate`.

Nie kopiujemy tego pliku pod nazwę `demo-02.json` i nie udajemy, że powstał w trakcie pokazu. Wariant awaryjny jest dowodem, że wynik jest odtwarzalny, ale nie zastępuje sprawdzenia, że CLI działa teraz.

## Przebieg 7 minut

| Czas | Slajd / część | Co mówimy | Dowód |
|---:|---|---|---|
| 0:00–0:40 | 1. Problem | „Kupujący nie potrzebuje jednej magicznej liczby — potrzebuje zakresu i oceny oferty.” | R1–R3, UC-01 |
| 0:40–1:30 | 2. Dane | „203 698 aut Używane z jednej migawki; ceny ofertowe, nie transakcyjne.” | `results/production/training-metrics.json` |
| 1:30–3:00 | 3. Metoda i baseline | „LightGBM bije medianę i osiąga MAPE 14,66%.” | `results/production/training-metrics.json` |
| 3:00–4:00 | 4. Architektura | „Formularz → walidacja → runtime → model + przedział → etykieta; brak ukrytego fallbacku.” | `docs/diagrams/sequence.mmd` |
| 4:00–5:20 | 5. Demo i testy | Poprawne wejście, wynik, błąd, 90 testów, mediana 1,257 s | `results/production/forecast.json`, `results/lab7/pytest.xml` |
| 5:20–6:15 | 6. Wnioski i ograniczenia | „Model porządkuje oferty, ale nie zastępuje wyceny eksperckiej.” | `docs/feature-importance.md`, `docs/interval.md` |
| 6:15–6:50 | 7. Wkład | „Każdy zakres ma dowód w repozytorium.” | `docs/tests.md`, historia git |
| 6:50–7:00 | Zamknięcie | Zaproszenie do pytań; wskazanie taga `v1.0.0` | Issue odbioru |

## Trzy najważniejsze stwierdzenia

| Stwierdzenie | Dowód | Czego nie wolno wywnioskować |
|---|---|---|
| Model jest wyraźnie lepszy od baseline: MAE 14 049,05 PLN vs 31 391,63 PLN na tym samym teście 80/20. | [`model_comparison.csv`](../results/feature-importance/otomoto-2026-11-01/20261129T191402Z-4bfd5281/model_comparison.csv) | Nie oznacza, że model jest gotowy produkcyjnie ani że jego błąd jest akceptowalny dla każdego auta. |
| Próg R6 jest spełniony: MAPE 14,66% (artefakt, 70/15/15) wobec celu ok. 15%. | [`training-metrics.json`](../results/production/training-metrics.json) | Można mówić, że model spełnia próg na tej migawce, ale nie gwarantuje tego na każdym rynku. |
| Przedział jest skalibrowany i zawiera prognozę: pokrycie empiryczne 0,806 przy nominalnym 0,8 na 30 555 wierszach testu. | [`training-metrics.json`](../results/production/training-metrics.json), [`docs/interval.md`](interval.md) | Nie jest to gwarancja dla pojedynczego auta, zwłaszcza skrajnego; przedział jest globalny, nie per marka/model. |

## Wymagania i statusy

| ID | Kryterium | Status | Dowód |
|---|---|---|---|
| R1 | poprawna cena w PLN w kilka sekund | spełnione w zakresie prototypu; mediana 1,257 s | T-01, T-10, `results/lab7/timing.csv` |
| R2 | przedział wokół prognozy | spełnione; pokrycie 0,806 | `tests/test_integration.py`, `results/production/training-metrics.json` |
| R3 | etykieta `below` / `around` / `above` | spełnione dla API/CLI | `tests/test_api.py`, demo `around_estimate` |
| R4 | ranking cech dla trzech metod | spełnione; raport i wykres | `docs/feature-importance.md`, `feature_importance.png` |
| R5 | czytelne błędy danych | spełnione dla udokumentowanych przypadków; luka BOM w [#20](https://github.com/kollekka/Marabuty/issues/20) | `tests/test_calculation.py`, `demo-bad-02` |
| R6 | lepsze MAE/RMSE/R² i MAPE ≤ 15% | **spełnione**: MAPE 14,66% | `results/production/` |

## Próba i obserwacje

Protokół próby z pomiarem czasu, obserwacjami, poprawką i ponownym sprawdzeniem znajduje się w [`docs/rehearsal.md`](rehearsal.md). Próba zajęła **6:55**; po poprawkach **6:58**. Najdłuższa część to metoda (1:30), demo poprawne 1,4 s, błędne 1,1 s. Slajdy i PDF są w [`slides.pptx`](../slides.pptx) oraz [`slides.pdf`](../slides.pdf); źródło treści to [`docs/slides.md`](slides.md).

## Pytania po prezentacji

| Pytanie | Krótka odpowiedź |
|---|---|
| Dlaczego nie ma ceny transakcyjnej? | Dane źródłowe to ogłoszenia; ceny transakcyjne nie są dostępne. Model uczy się oczekiwań sprzedających. |
| Czy 90 testów wystarczy? | Testy pokrywają kontrakt, walidację, artefakt i CLI; nie zastępują testów użyteczności ani walidacji na nowej migawce. |
| Czy model jest dokładny? | Jest lepszy od baseline i osiąga MAPE 14,66%; wynik nadal jest orientacyjny i dotyczy jednej migawki. |
| Co z autami skrajnymi? | Przedział jest globalny; dla rzadkich i drogich aut może być zbyt wąski lub zbyt szeroki. To jawnie opisane ograniczenie. |
| Czy można ufać etykiecie? | Etykieta wynika z porównania ceny ofertowej z przedziałem R2; nie jest rekomendacją inwestycyjną. |
| Co dalej? | Kolejna migawka, podział czasowy, walidacja na nowym okresie, szersza analiza segmentów i ewentualnie model drzewiasty. |
