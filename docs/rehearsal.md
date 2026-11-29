# Wynik próby prezentacji

## Zakres

| Element | Wartość |
|---|---|
| Data | 2026-11-29 |
| Wersja | tag `v1.0.0` |
| Prowadzący | B (Kacper Stopa) |
| Publiczność | brak; próba przed prezentacją |
| Slajdy | 7, zmieniane ręcznie |
| Materiał | `slides.pptx`, scenariusz `docs/presentation.md` |
| Demo | `python -m src.main` na `data/test/forecast-request.json` |
| Limit | 7:00 |

## Czas przebiegu

| Od | Do | Etap | Co się działo | Czas |
|---:|---:|---|---|---:|
| 0:00 | 0:40 | Problem i zespół | pytanie o Corollę, R1–R3 | 0:40 |
| 0:40 | 1:30 | Dane | liczebność, migawka, ceny ofertowe | 0:50 |
| 1:30 | 3:00 | Metoda i baseline | wykres MAE, wybór Ridge, próg MAPE | 1:30 |
| 3:00 | 4:00 | Architektura | ścieżka formularz → API → model → etykieta | 1:00 |
| 4:00 | 5:20 | Demo i testy | poprawny wynik, błąd, testy, czas CLI | 1:20 |
| 5:20 | 6:15 | Wnioski i ograniczenia | ranking cech, granice wniosku | 0:55 |
| 6:15 | 6:50 | Wkład | role i dowody w repo | 0:35 |
| 6:50 | 6:55 | Zamknięcie | zaproszenie do pytań | 0:05 |

**Całość: 6:55.** Zapas do limitu: 5 s.
Demo poprawne: **1,4 s**; demo błędne: **1,1 s**. Czasy CLI obejmują start procesu, wczytanie artefaktu, walidację, predykcję i zapis.

## Obserwacje

| Czas | Typ | Obserwacja | Poprawka | Jak potwierdzić efekt |
|---:|---|---|---|---|
| 0:35 | stwierdzenie bez dowodu | „Cena w kilka sekund” brzmi jak obietnica, ale nie ma liczby. | W karcie R1 dopisano `T-10: mediana 1,501 s`. | Slajd 1 po przebudowie: liczba jest widoczna obok R1. |
| 2:10 | niezrozumiały fragment | Tytuł „Ridge bije medianę” sugerował, że Ridge jest najlepszy, a wykres pokazuje niższe MAE dla lasu i HGB. | Tytuł zmieniono na „Ridge bije baseline”; dodano podtytuł, że RF/HGB mają niższe MAE, ale MAPE 21,7–22,1%. | Slajd 3: tytuł i podtytuł mówią to samo, co wykres. |
| 2:50 | niezrozumiały fragment | `0,802` nie było powiązane z podziałem danych; można było pomylić je z wynikiem 80/20. | W karcie dopisano `artefakt 70/15/15; 30 555 testów`. | Slajd 3: etykieta i liczba są w jednym polu. |
| 4:50 | możliwa pomyłka | UI pokazuje `70 113 zł`, a JSON `70 112,82 PLN`; wyglądało to jak rozbieżność. | Dodano punkt „UI zaokrągla do 70 113 zł; to ten sam wynik”. | Slajd 5: obie wartości są opisane obok siebie. |
| 5:45 | pytanie o ograniczenia | „Czy przedział działa dla każdego auta, także skrajnego?” | Dopisano „Przedział globalny; skrajne auta mogą wypaść poza zakres”. | Slajd 6: ograniczenie jest w sekcji „Granice wniosku”. |
| 6:25 | stwierdzenie bez dowodu | „Domykanie luk” przypisywało A więcej, niż wynika z historii zmian. | Zmieniono na „Audyt dokumentacji i zgłoszenie #20 (BOM)”. | Slajd 7: zakres A zgadza się z `docs/tests.md` i Issue #20. |

## Wprowadzona poprawka

Najważniejsza poprawka dotyczy slajdu 3. Wcześniejszy tytuł „Ridge bije medianę” był prawdziwy tylko względem baseline, ale na wykresie obok widać było niższe MAE dla lasu losowego i HistGradientBoosting. Widz mógł zapytać: „to dlaczego nie las losowy?”.

Po poprawce slajd mówi wprost:

- Ridge bije **baseline** (14 049,05 PLN vs 31 391,63 PLN MAE);
- las losowy i HGB mają niższe MAE (12 776,56 i 12 935,75 PLN), ale MAPE 22,09% i 21,68%;
- wybór Ridge wynika z interpretowalności i stabilności, a nie z najniższego MAE;
- próg R6 (MAPE ≤ 15%) nadal nie jest spełniony.

To usuwa sprzeczność między tytułem a wykresem bez ukrywania gorszych wyników Ridge.

## Ponowne sprawdzenie

Po poprawkach slajdy zostały przebudowane, a PDF wyrenderowany ponownie. Sprawdzono strony 1, 3, 5 i 6:

- strona 1: R1 ma `T-10: mediana 1,501 s`, brak nachodzenia tekstu;
- strona 3: tytuł „Ridge bije baseline”, podtytuł o RF/HGB, `0,802` z etykietą `artefakt 70/15/15`;
- strona 5: widoczne `70 112,82 PLN` i wyjaśnienie zaokrąglenia do `70 113 zł`;
- strona 6: dopisane ograniczenie dla skrajnych aut.

Demo po poprawkach zapisano jako `results/lab8/demo-03.json`. Porównanie z `demo-02.json`:

| Pole | Wynik |
|---|---|
| `estimated_price_pln` | identyczne: 70 112,81807144648 |
| `prediction_interval_pln` | identyczne: 53 302,70068944387–86 922,9354534491 |
| `comparison` | identyczne: `around_estimate` |
| `model_version`, `data_version` | identyczne: `ridge-used-v1`, `otomoto-2026-11-01` |
| `generated_at` | inne, zgodnie z nowym przebiegiem |

**Ponowny przebieg: 6:58.** Bez nowych niejasności i bez przekroczenia 7 minut. Poprawka nie zmieniła wyniku demo, tylko sposób jego pokazania.

## Wniosek

Pokaz mieści się w limicie z zapasem 2–5 s. Najdłuższa część to metoda (1:30), więc przy pytaniach z sali trzeba skrócić omówienie wykresu, a nie demo. Wariant awaryjny pozostaje zapisany w `results/lab6/forecast.json` i jest jawnie oznaczony jako wcześniejszy wynik, nie nowy przebieg.
