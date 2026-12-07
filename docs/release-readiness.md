# Gotowość wydania

Dokument opisuje stan wersji przeznaczonej do prezentacji: model, testy, główny przepływ, wydanie i znane ograniczenia.

## 1. Wersja i zakres

Prezentowana wersja to tag **`v1.1.0`**. Zawiera model produkcyjny LightGBM `lgbm-used-v1` oraz aktualny interfejs API, CLI i formularz React.

Wersja `v1.0.0` pozostaje historycznym wydaniem modelu Ridge i nie jest przesuwana.

## 2. Model

Model jest trenowany na pełnym przetworzonym zbiorze aut `Używane` z migawki `otomoto-2026-11-01`:

- wiersze po filtrze: **203 698**,
- podział: **142 588 trening / 30 555 kalibracja / 30 555 test**,
- metoda: **LightGBM** na `log1p(price_pln)`,
- cechy: **17** (4 techniczne, 6 flag stanu i historii, 7 kategorycznych),
- przedział: **Mondrian split conformal**, pokrycie nominalne **0,8**,
- `model_version`: **`lgbm-used-v1`**,
- `data_version`: **`otomoto-2026-11-01`**.

Metryki na teście:

| Metryka | Wartość |
|---|---:|
| MAE | 8 857,86 PLN |
| RMSE | 26 909,78 PLN |
| R² | 0,9246 |
| MAPE | 14,66% |
| pokrycie przedziału | 0,806 |
| mediana szerokości przedziału | 17 686,08 PLN |

R6 jest spełnione na tym teście: model poprawia MAE, RMSE i R² względem baseline oraz osiąga MAPE poniżej 15%.

## 3. Testy i build

| Kontrola | Wynik |
|---|---|
| Testy backendu | **91 passed** |
| Testy frontendu | **11 passed** |
| Build frontendu | kod 0 |
| CI | workflow `.github/workflows/check.yml` |

Aktualny raport JUnit: `results/production/pytest.xml`.

## 4. Główny przepływ

CLI:

```powershell
python -m src.main --input data/test/forecast-request.json `
  --output results/production/forecast.json
```

Wynik dla próbki:

- prognoza: **71 547,45 PLN**,
- przedział: **61 257,85–83 565,38 PLN**,
- ocena: **`around_estimate`**,
- waluta: **PLN**,
- model: **`lgbm-used-v1`**,
- dane: **`otomoto-2026-11-01`**.

API działa przez `POST /predict`, a formularz React obsługuje ten sam kontrakt, w tym sześć pól stanu i historii: `Uszkodzony`, `Bezwypadkowy`, `Serwisowany w ASO`, `Pierwszy właściciel`, `Zarejestrowany w Polsce`, `Importowany`.

## 5. Wydanie

- tag: **`v1.1.0`**,
- tag w repozytorium: <https://github.com/kollekka/Marabuty/tree/v1.1.0>,
- punkt wejścia: [README](../README.md),
- raport: [docs/report.md](report.md),
- testy: [docs/tests.md](tests.md),
- przewodnik użytkownika: [docs/user-guide.md](user-guide.md).

## 6. Gotowość

Wersja jest gotowa do prezentacji:

- model, API, CLI i formularz działają end-to-end,
- testy backendu i frontendu przechodzą,
- artefakt modelu i manifest są kompletne,
- wynik jest identyfikowalny przez `model_version` i `data_version`,
- przedział niepewności jest wyznaczany i prezentowany w interfejsie.

## 7. Ograniczenia

- dane pochodzą z jednej migawki i dotyczą cen ofertowych, nie transakcyjnych,
- brak historii cen i drugiej migawki uniemożliwia ocenę zmian w czasie,
- model nie uwzględnia stanu technicznego poza sześcioma flagami z ogłoszenia,
- ranking cech jest zależny od modelu i nie jest wnioskiem przyczynowym,
- przedział pokrywa 0,806 na teście pełnego zbioru; wynik wymaga potwierdzenia na kolejnych migawkach.
