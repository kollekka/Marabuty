# Ranking ważności cech (R4)

## Cel

R4 wymaga rankingu cech i wykresu dla co najmniej trzech metod
predykcyjnych. Baseline mediany pozostaje osobnym punktem odniesienia, a nie
trzecią metodą z ważnością cech.

Raport obejmuje:

- Ridge z `log1p(price_pln)` i `alpha=1.0`,
- las losowy,
- HistGradientBoosting,

oraz baseline mediany dla pary `make`+`model` z fallbackiem do `make` i
mediany globalnej. Wszystkie modele uczą się na tym samym podziale
train/test i tych samych 12 cechach z `MODEL_FEATURES`.

## Dane i podział

| Element | Wartość |
|---|---|
| Plik wejściowy | `data/processed/full-2026-11-01.csv` |
| Wersja danych | `otomoto-2026-11-01` |
| Zakres | `new_used = Używane`, 203 698 rekordów |
| Podział | 80/20, ziarno 42: 162 958 train / 40 740 test |
| Cel | `price_pln`, modelowany przez `log1p` |
| Cechy | `year`, `mileage_km`, `engine_cc`, `engine_power_km`, `make`, `model`, `fuel_type`, `gearbox`, `transmission`, `body_type`, `new_used`, `region` |

Pełny przetworzony plik nie jest częścią tego commita; powstaje przez
`scripts/prepare_data.py` z migawki `data/full-2026-11-01.csv`. Dla mniejszej
próbki skrypt wypisuje ostrzeżenie i zapisuje `sample_limited: true` w
`run.json`.

## Metody ważności

Każda metoda ma ranking policzony sposobem właściwym dla modelu:

| Metoda | Sposób rankingu | Uzasadnienie |
|---|---|---|
| Ridge | Zgrupowane standaryzowane współczynniki: dla każdej cechy suma `coef² · var` po jej kolumnach one-hot i kolumnie liczbowej, znormalizowana do 100%. | Współczynniki liniowe są naturalną miarą wkładu, ale po one-hot trzeba je zgrupować i zważyć wariancją kolumny, żeby liczba poziomów kategorii nie zawyżała wyniku. |
| Las losowy | Wbudowana ważność impurity (MDI) z 120 drzew, głębokość 14. | Model drzewiasty udostępnia ważność impurity; ranking opisuje, jak często cecha poprawia podział w drzewach. |
| HistGradientBoosting | Permutation importance na 20 000 losowych wierszy testu, 5 powtórzeń; scorer to ujemne MAE w PLN po odwróceniu `log1p`. | HistGradientBoosting nie ma wbudowanej ważności; permutation importance mierzy wzrost błędu tego konkretnego modelu po przetasowaniu cechy. |

W lasie i HistGradientBoosting kategorie są kodowane porządkowo
(`OrdinalEncoder`), bo one-hot przy 203 tys. wierszy byłby niepraktyczny.
Kolejność kodów jest arbitralna; drzewa radzą sobie z takim kodowaniem, ale
ranking kategorii jest przybliżony.

## Wyniki modeli

| Metoda | MAE [PLN] | RMSE [PLN] | R² | MAPE [%] |
|---|---:|---:|---:|---:|
| las losowy | **12 776,56** | 38 590,81 | 0,8392 | 22,09 |
| HistGradientBoosting | 12 935,75 | 37 739,99 | 0,8462 | **21,68** |
| Ridge | 14 049,05 | **37 291,37** | **0,8498** | 24,50 |
| baseline mediany | 31 391,63 | 63 154,23 | 0,5693 | 67,21 |

Las losowy ma najniższe MAE, HistGradientBoosting najlepsze MAPE, a Ridge
najniższe RMSE i najwyższe R². Wszystkie trzy modele są wyraźnie lepsze od
baseline. W tym porównaniu na 12 cechach żaden nie osiąga progu MAPE ok. 15%;
najlepszy wynik to 21,68%. Model produkcyjny LightGBM z 17 cechami osiąga
14,66% MAPE na pełnym zbiorze — szczegóły w [docs/model.md](model.md).

## Ranking cech

Wartości w procentach; 100% to suma ważności w danej metodzie. Tabela jest
posortowana według rangi HistGradientBoosting.

| Cecha | Ridge [%] | Las losowy [%] | HistGradientBoosting [%] |
|---|---:|---:|---:|
| rok produkcji (`year`) | 38,61 | 61,62 | 39,74 |
| moc (`engine_power_km`) | 2,64 | 26,61 | 21,99 |
| przebieg (`mileage_km`) | 9,28 | 4,18 | 11,17 |
| pojemność (`engine_cc`) | 0,54 | 2,55 | 8,92 |
| marka (`make`) | 24,01 | 1,31 | 7,31 |
| model (`model`) | 20,72 | 1,43 | 3,37 |
| skrzynia (`gearbox`) | 0,37 | 0,30 | 1,90 |
| nadwozie (`body_type`) | 0,33 | 0,67 | 2,01 |
| napęd (`transmission`) | 0,19 | 0,67 | 1,72 |
| paliwo (`fuel_type`) | 1,07 | 0,34 | 1,70 |
| region (`region`) | 2,24 | 0,32 | 0,17 |
| stan (`new_used`) | 0,00 | 0,00 | 0,00 |

`new_used` ma zerową ważność, bo cały analizowany zbiór to auta `Używane`.
Nie jest to błąd: cecha jest stała w zakresie R4.

Pełny ranking z 12 cechami i surowymi wartościami znajduje się w
`feature_importance.csv` w katalogu runu. Wykres:

![Ważność cech dla trzech metod](../results/feature-importance/otomoto-2026-11-01/20261129T191402Z-4bfd5281/feature_importance.png)

## Interpretacja

- **Rok produkcji dominuje we wszystkich metodach.** W lesie odpowiada za
  61,6% ważności, w Ridge i HistGradientBoosting za około 39–40%. To zgodne
  z intuicją: rok jest silnym proxy wieku i standardu technologicznego auta.
- **Moc silnika jest druga w modelach drzewiastych** (22,0–26,6%), ale w
  Ridge tylko 2,6%. Ridge rozkłada część wpływu na markę i model, które są
  silnie skorelowane z mocą i segmentem auta.
- **Marka i model są ważne w Ridge** (łącznie 44,7%), a w drzewach mniej
  (2,7–10,7%). Jedna gorąca kategoria w Ridge ma duży współczynnik, a
  drzewa częściej dzielą po roku, mocy i przebiegu, więc impurity przypisuje
  tym cechom większą część.
- **Przebieg i pojemność** są trzecią i czwartą cechą w modelach drzewiastych,
  co jest spójne z typowym rynkiem aut używanych.
- **Region, paliwo, nadwozie i napęd** mają mały, ale niezerowy wkład.
  Region jest ważniejszy w Ridge (2,2%) niż w drzewach (0,2–0,3%).

Ranking nie dowodzi przyczynowego wpływu cech na cenę. Pokazuje, jak dany
model wykorzystuje informację w predykcji na tej migawce i tym podziale.

## Odtworzenie

Wymagany jest pełny przetworzony plik z `scripts/prepare_data.py`:

```powershell
python scripts/feature_importance.py data/processed/full-2026-11-01.csv `
    --data-version otomoto-2026-11-01 `
    --test-size 0.2 --seed 42 `
    --rf-trees 120 --hgb-iterations 200 `
    --permutation-repeats 5 --permutation-rows 20000
```

Skrypt tworzy unikalny katalog
`results/feature-importance/<data_version>/<run_id>/` z plikami:

| Plik | Zawartość |
|---|---|
| `feature_importance.csv` | `method`, `importance_method`, `feature`, `feature_label`, `importance_pct`, `importance_raw`, `rank` |
| `model_comparison.csv` | metryki baseline, Ridge, lasu losowego i HistGradientBoosting |
| `feature_importance.png` | trzy panele wykresu ważności cech |
| `run.json` | data_version, SHA256 wejścia, parametry modeli, seed, podział i status |

Ponowne uruchomienie tworzy nowy katalog i nie nadpisuje poprzedniego runu.
Wszystkie parametry są zapisane w `run.json`; ten sam plik wejściowy i te
same parametry dają ten sam wynik (modele mają stałe `random_state`).

## Ważność cech modelu produkcyjnego

Model produkcyjny LightGBM korzysta z 17 cech opisanych w
[docs/model.md](model.md). Poniżej ranking według sumarycznego zysku
(`gain`) z artefaktu `lgbm-used-v1`:

| Cecha | Udział w zysku |
|---|---:|
| `year` | 52,2% |
| `engine_power_km` | 14,1% |
| `model` | 12,0% |
| `gearbox` | 7,8% |
| `mileage_km` | 5,5% |
| `damaged` | 2,7% |
| `engine_cc` | 2,2% |
| `make` | 1,5% |
| `transmission` | 0,5% |
| `region` | 0,3% |

Pozostałe cechy (flagi historii, paliwo, nadwozie) mają mniejszy udział w
podziałach, ale razem poprawiają wynik. Rok produkcji dominuje, bo jest
najsilniejszym przybliżeniem wieku i standardu auta. Moc, model i skrzynia
biegów różnicują segment rynku. `damaged` jest najważniejszą flagą stanu.

## Ograniczenia

- Jedna migawka danych i jeden losowy podział; brak walidacji na innym
  okresie lub rynku.
- Ranking drzew jest przybliżony przez porządkowe kodowanie kategorii.
  MDI faworyzuje cechy o wielu unikalnych wartościach, a permutation
  importance zależy od próbki testowej.
- Ważność mierzy użycie cechy przez model, nie wpływ przyczynowy na cenę.
- W porównaniu na 12 cechach najlepsze MAPE wynosi 21,68%; model produkcyjny
  LightGBM z dodatkowymi flagami osiąga 14,66%.
- Pełny przetworzony plik jest generowany lokalnie; bez niego skrypt można
  uruchomić na próbce, ale zapisze `sample_limited: true` i wynik nie będzie
  reprezentatywny.
