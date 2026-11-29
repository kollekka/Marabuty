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
| 3 najważniejsze stwierdzenia | [Do uzupełnienia w A2 — stwierdzenie, dowód, czego nie wolno wywnioskować.] |
| Limit wystąpienia | 7 minut |
| Podział slajdów i części | A: problem, dane, wnioski; B: działanie i demo; C: architektura, testy, wydanie, wkład |
| Zamrożenie treści | 70. minuta |
| Wymagania z Lab 2 i statusy z Lab 7 | [Do uzupełnienia w A2 na podstawie `docs/tests.md`.] |

## Demonstracja

[Do uzupełnienia przez osobę B.]

## Próba

[Do uzupełnienia przez osobę B: czas, obserwacje, poprawka, ponowne sprawdzenie.]

## Pytania po prezentacji

[Do uzupełnienia przez osobę B; A przygotowuje odpowiedzi o dane, zakres i ograniczenia.]
