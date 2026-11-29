# Prezentacja projektu Marabuty — scenariusz i próba

## Kontrakt prezentacji

| Ustalenie | Wartość |
|---|---|
| Prezentowana wersja (nazwa taga) | `v1.0.0` |
| Scenariusz demo: wejście | `data/test/forecast-request.json` — Toyota Corolla, 2020, 65 000 km, cena ofertowa 64 000 PLN |
| Scenariusz demo: polecenie | `python -m src.main --input data/test/forecast-request.json --output results/lab8/demo-01.json` |
| Scenariusz demo: oczekiwany wynik | Kod 0; prognoza ok. 70 112,82 PLN, przedział ok. 53 302,70–86 922,94 PLN, `around_estimate`, `currency = PLN`, `ridge-used-v1` |
| Przypadek błędny | To samo polecenie z kopią wejścia bez pola `model`; kod 1, komunikat `Niepoprawne dane wejściowe: model: Field required`, brak pliku wyniku |
| Wariant awaryjny | Zapisany wynik tej samej wersji: `results/lab6/forecast.json`; jawnie oznaczony jako wynik wcześniejszego wykonania, nie nowy przebieg |
| 3 najważniejsze stwierdzenia | 1) Ridge poprawia MAE/RMSE/R² względem baseline na próbce Lab 4, ale MAPE 33,35% i 25,84% nie spełnia progu 15% (dowód: `results/lab4/`, testy; nie wolno uogólniać na rynek). 2) UC-01 działa end-to-end: poprawny JSON daje prognozę, przedział i etykietę, a błąd kod ≠ 0 bez ceny 0 (dowód: 89 testów, CLI; braki: BOM #20, brak testów użyteczności). 3) Wynik jest identyfikowalny przez `model_version`, `data_version` i SHA256, a wersja ma tag `v1.0.0` (dowód: manifest, processing; jedna migawka, brak cen transakcyjnych). |
| Limit wystąpienia | 7 minut |
| Podział slajdów i części | A: problem, dane, wnioski; B: działanie i demo; C: architektura, testy, wydanie, wkład |
| Zamrożenie treści | 70. minuta |
| Wymagania z Lab 2 i statusy z Lab 7 | R1 spełnione (poprawność, mediana 1,501 s); R2 spełnione w prototypie (pokrycie 0,802); R3 spełnione (API/CLI); R4 spełnione w raporcie, brak widoku w React; R5 spełnione dla udokumentowanych błędów, luka BOM #20; R6 niespełnione (MAPE 24,32–33,35% > 15%). Szczegóły: `docs/tests.md` i `docs/report.md` 5.4. |

## Demonstracja

[Do uzupełnienia przez osobę B.]

## Próba

[Do uzupełnienia przez osobę B: czas, obserwacje, poprawka, ponowne sprawdzenie.]

## Pytania po prezentacji

[Do uzupełnienia przez osobę B; A przygotowuje odpowiedzi o dane, zakres i ograniczenia.]
