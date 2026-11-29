# Prezentacja projektu Marabuty — scenariusz i przebieg demonstracji

## Kontrakt prezentacji

| Ustalenie | Wartość |
|---|---|
| Prezentowana wersja | tag **`v1.0.0`**; dokładny commit odczytuje `git rev-parse 'v1.0.0^{commit}'` |
| Temat | Orientacyjna wycena używanego samochodu z przedziałem niepewności i oceną ceny oferty |
| Odbiorca | osoba kupująca lub sprzedająca auto; projekt zaliczeniowy, nie usługa produkcyjna |
| Wejście demo | [`data/test/forecast-request.json`](../data/test/forecast-request.json) — Toyota Corolla, 2020, 65 000 km, 1 798 cm³, 122 KM, hybryda, automat, cena ofertowa 64 000 PLN |
| Polecenie demo | `python -m src.main --input data/test/forecast-request.json --output results/lab8/demo-02.json` |
| Oczekiwany wynik | kod 0; prognoza **70 112,82 PLN**, przedział **53 302,70–86 922,94 PLN**, `around_estimate`, `currency = PLN`, `model_version = ridge-used-v1`, `data_version = otomoto-2026-11-01` |
| Znaczenie wyniku | prognoza jest ceną **ofertową** w PLN; przedział jest orientacyjny i zawiera prognozę; cena 64 000 PLN mieści się w przedziale, więc oferta jest „w granicach prognozy” |
| Przypadek błędny | kopia wejścia bez pola `model`: [`data/test/forecast-request-bad.json`](../data/test/forecast-request-bad.json); polecenie z `--output results/lab8/demo-bad-02.json` |
| Oczekiwany błąd | kod 1; komunikat `ERROR: Niepoprawne dane wejściowe: model: Field required`; **brak pliku** `results/lab8/demo-bad-02.json` |
| Wariant awaryjny | [`results/lab6/forecast.json`](../results/lab6/forecast.json) — **zapisany wynik wcześniejszego wykonania** tego samego artefaktu i tego samego wejścia (`generated_at = 2026-11-29T19:31:41Z`). Oznaczyć jawnie: „to nie jest nowy przebieg”; nie podmieniać nim wyniku demo |
| Nowe nazwy wyników | `results/lab8/demo-02.json` i `results/lab8/demo-bad-02.json`; CLI nie nadpisuje istniejących plików bez `--force`. W świeżym klonie tagu `demo-02.json` już istnieje, więc do odbioru użyj nowej nazwy, np. `results/odbior/demo-odbior.json`; nie używaj `--force` tylko po to, aby „przejść” demo. |
| 3 najważniejsze stwierdzenia | 1) Ridge poprawia MAE/RMSE/R² względem baseline na próbce Lab 4, ale MAPE 33,35% i 25,84% nie spełnia progu 15% (dowód: `results/lab4/`, testy; nie wolno uogólniać na rynek). 2) UC-01 działa end-to-end: poprawny JSON daje prognozę, przedział i etykietę, a błąd kod ≠ 0 bez ceny 0 (dowód: 89 testów, CLI; braki: BOM #20, brak testów użyteczności). 3) Wynik jest identyfikowalny przez `model_version`, `data_version` i SHA256, a wersja ma tag `v1.0.0` (dowód: manifest, processing; jedna migawka, brak cen transakcyjnych). |
| Limit wystąpienia | 7 minut łącznie z demo; pytania po prezentacji osobno |
| Podział slajdów | A: problem, dane, wnioski; B: działanie i demo; C: architektura, testy, wydanie, wkład |
| Zamrożenie treści | 70. minuta; po tym czasie zmieniamy tylko literówki i błędy merytoryczne |
| Wymagania z Lab 2 i statusy z Lab 7 | R1 spełnione (poprawność, mediana 1,501 s); R2 spełnione w prototypie (pokrycie 0,802); R3 spełnione (API/CLI); R4 spełnione w raporcie, brak widoku w React; R5 spełnione dla udokumentowanych błędów, luka BOM #20; R6 niespełnione (MAPE 24,32–33,35% > 15%). Szczegóły: `docs/tests.md` i `docs/report.md` 5.4. |
| Źródło slajdów | [`docs/slides.md`](slides.md) i generator [`scripts/build_slides.py`](../scripts/build_slides.py); eksport `slides.pptx` / `slides.pdf` |

## Demonstracja krok po kroku

### 1. Poprawne wejście (45 s)

Plik wejściowy zawiera pełny kontrakt `POST /predict`: markę, model, rok, przebieg, pojemność, moc, paliwo, skrzynię, napęd, nadwozie, województwo i cenę ofertową. `new_used` ustawia serwer na `Używane`.

```powershell
python -m src.main --input data/test/forecast-request.json `
  --output results/lab8/demo-02.json
```

W świeżym klonie tagu plik `results/lab8/demo-02.json` jest już zapisany, więc CLI odmówi nadpisania. To oczekiwane zachowanie. Do odbioru lub kolejnej próby wybierz nową nazwę, np. `results/odbior/demo-odbior.json`; nie dodawaj `--force` tylko po to, by pokaz „przeszedł”.

Oczekiwany wynik na konsoli:

```text
INFO: Zapisano wynik: results\lab8\demo-02.json
INFO: Prognoza: 70112.82 PLN, przedział: 53302.70-86922.94 PLN, ocena: around_estimate
```

Wynik w pliku ma jednostkę `PLN` i wersje artefaktu. Prognoza **70 112,82 PLN** oznacza orientacyjną cenę ofertową auta. Przedział **53 302,70–86 922,94 PLN** oznacza zakres niepewności: przy nominalnym pokryciu 0,8 około 80% podobnych aut powinno mieścić się w takim przedziale. Etykieta **`around_estimate`** oznacza, że cena ofertowa 64 000 PLN jest wewnątrz przedziału. Formularz pokazuje zaokrąglenie do pełnych złotych (70 113 zł, 53 303–86 923 zł), dlatego na slajdzie trzeba podać obie reprezentacje.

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

Jeśli demo na żywo nie zadziała, pokazujemy [`results/lab6/forecast.json`](../results/lab6/forecast.json) i mówimy wprost:

> To zapisany wynik wcześniejszego wykonania tego samego artefaktu, a nie nowy przebieg. Plik powstał 2026-11-29T19:31:41Z; prognoza 70 112,82 PLN, przedział 53 302,70–86 922,94 PLN, etykieta `around_estimate`.

Nie kopiujemy tego pliku pod nazwę `demo-02.json` i nie udajemy, że powstał w trakcie pokazu. Wariant awaryjny jest dowodem, że wynik jest odtwarzalny, ale nie zastępuje sprawdzenia, że CLI działa teraz.

## Przebieg 7 minut

| Czas | Slajd / część | Co mówimy | Dowód |
|---:|---|---|---|
| 0:00–0:40 | 1. Problem | „Kupujący nie potrzebuje jednej magicznej liczby — potrzebuje zakresu i oceny oferty.” | R1–R3, UC-01 |
| 0:40–1:30 | 2. Dane | „203 698 aut Używane z jednej migawki; ceny ofertowe, nie transakcyjne.” | `results/lab6/training-metrics.json` |
| 1:30–3:00 | 3. Metoda i baseline | „Ridge bije medianę, ale MAPE 24,5% nie spełnia progu 15%.” | `model_comparison.csv` |
| 3:00–4:00 | 4. Architektura | „Formularz → walidacja → runtime → model + przedział → etykieta; brak ukrytego fallbacku.” | `docs/diagrams/sequence.mmd` |
| 4:00–5:20 | 5. Demo i testy | Poprawne wejście, wynik, błąd, 89 testów, mediana 1,501 s | `results/lab8/demo-02.json`, `results/lab8/pytest.xml` |
| 5:20–6:15 | 6. Wnioski i ograniczenia | „Model porządkuje oferty, ale nie zastępuje wyceny eksperckiej.” | `docs/feature-importance.md`, `docs/interval.md` |
| 6:15–6:50 | 7. Wkład | „Każdy zakres ma dowód w repozytorium.” | `docs/tests.md`, historia git |
| 6:50–7:00 | Zamknięcie | Zaproszenie do pytań; wskazanie taga `v1.0.0` | Issue odbioru |

## Trzy najważniejsze stwierdzenia

| Stwierdzenie | Dowód | Czego nie wolno wywnioskować |
|---|---|---|
| Model jest wyraźnie lepszy od baseline: MAE 14 049,05 PLN vs 31 391,63 PLN na tym samym teście 80/20. | [`model_comparison.csv`](../results/feature-importance/otomoto-2026-11-01/20261129T191402Z-4bfd5281/model_comparison.csv) | Nie oznacza, że model jest gotowy produkcyjnie ani że jego błąd jest akceptowalny dla każdego auta. |
| Próg R6 nie jest spełniony: MAPE 24,50% (Ridge, 80/20) i 24,32% (artefakt, 70/15/15) wobec celu ok. 15%. | [`comparison.csv`](../results/lab4/comparison.csv), [`training-metrics.json`](../results/lab6/training-metrics.json) | Nie można mówić „model osiąga wymaganą dokładność”; można mówić „jest lepszy od baseline, ale próg błędu pozostaje otwarty”. |
| Przedział jest skalibrowany i zawiera prognozę: pokrycie empiryczne 0,802 przy nominalnym 0,8 na 30 555 wierszach testu. | [`training-metrics.json`](../results/lab6/training-metrics.json), [`docs/interval.md`](interval.md) | Nie jest to gwarancja dla pojedynczego auta, zwłaszcza skrajnego; przedział jest globalny, nie per marka/model. |

## Wymagania i statusy

| ID | Kryterium | Status | Dowód |
|---|---|---|---|
| R1 | poprawna cena w PLN w kilka sekund | spełnione w zakresie prototypu; mediana 1,501 s | T-01, T-10, `results/lab7/timing.csv` |
| R2 | przedział wokół prognozy | spełnione; pokrycie 0,802 | `tests/test_integration.py`, `results/lab6/training-metrics.json` |
| R3 | etykieta `below` / `around` / `above` | spełnione dla API/CLI | `tests/test_api.py`, demo `around_estimate` |
| R4 | ranking cech dla trzech metod | spełnione; raport i wykres | `docs/feature-importance.md`, `feature_importance.png` |
| R5 | czytelne błędy danych | spełnione dla udokumentowanych przypadków; luka BOM w [#20](https://github.com/kollekka/Marabuty/issues/20) | `tests/test_calculation.py`, `demo-bad-02` |
| R6 | lepsze MAE/RMSE/R² i MAPE ≤ 15% | **częściowo**: lepsze metryki, MAPE 24,3–24,5% > 15% | `results/lab4/`, `results/lab6/` |

## Próba i obserwacje

Protokół próby z pomiarem czasu, obserwacjami, poprawką i ponownym sprawdzeniem znajduje się w [`docs/rehearsal.md`](rehearsal.md). Próba zajęła **6:55**; po poprawkach **6:58**. Najdłuższa część to metoda (1:30), demo poprawne 1,4 s, błędne 1,1 s. Slajdy i PDF są w [`slides.pptx`](../slides.pptx) oraz [`slides.pdf`](../slides.pdf); źródło treści to [`docs/slides.md`](slides.md).

## Pytania po prezentacji

| Pytanie | Krótka odpowiedź |
|---|---|
| Dlaczego nie ma ceny transakcyjnej? | Dane źródłowe to ogłoszenia; ceny transakcyjne nie są dostępne. Model uczy się oczekiwań sprzedających. |
| Czy 89 testów wystarczy? | Testy pokrywają kontrakt, walidację, artefakt i CLI; nie zastępują testów użyteczności ani walidacji na nowej migawce. |
| Czy model jest dokładny? | Jest lepszy od baseline, ale MAPE 24,3–24,5% przekracza próg 15%; wynik jest orientacyjny. |
| Co z autami skrajnymi? | Przedział jest globalny; dla rzadkich i drogich aut może być zbyt wąski lub zbyt szeroki. To jawnie opisane ograniczenie. |
| Czy można ufać etykiecie? | Etykieta wynika z porównania ceny ofertowej z przedziałem R2; nie jest rekomendacją inwestycyjną. |
| Co dalej? | Kolejna migawka, podział czasowy, walidacja na nowym okresie, szersza analiza segmentów i ewentualnie model drzewiasty. |
