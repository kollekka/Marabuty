# Model produkcyjny wyceny samochodów

## Cel

Model produkcyjny odpowiada na pytanie, ile orientacyjnie może być warte używane
auto opisane parametrami z ogłoszenia. Wynik jest punktową prognozą ceny oraz
przedziałem niepewności. Model jest używany przez `POST /predict`, CLI
`python -m src.main` i formularz React.

## Dane

Model uczy się wyłącznie na samochodach `Używane` z migawki
`otomoto-2026-11-01`. Pełny przetworzony zbiór ma 228 318 rekordów i 81 kolumn;
po filtrze `new_used = Używane` pozostaje 203 698 rekordów.

Podział danych (ziarno 42):

| Część | Udział | Liczba wierszy |
|---|---:|---:|
| trening | 70% | 142 588 |
| kalibracja | 15% | 30 555 |
| test | 15% | 30 555 |

Pipeline uczy się wyłącznie na części treningowej. Kalibracja służy do
wyznaczenia kwantyli przedziału, a test tylko do raportowania metryk.

## Cechy

Model korzysta z 17 cech. Kolejność jest częścią kontraktu i musi być zgodna
z `MODEL_FEATURES` w `app/features.py` oraz z manifestem.

Liczbowe (10):

- `year` — rok produkcji,
- `mileage_km` — przebieg w kilometrach,
- `engine_cc` — pojemność silnika w cm³,
- `engine_power_km` — moc silnika w KM,
- `damaged` — ogłoszenie deklaruje uszkodzenie,
- `registered_pl` — auto zarejestrowane w Polsce,
- `first_owner` — pierwszy właściciel,
- `no_accident` — bezwypadkowy,
- `service_aso` — serwisowany w ASO,
- `imported` — importowany.

Kategoryczne (7):

- `make`, `model`, `fuel_type`, `gearbox`, `transmission`, `body_type`,
  `region`.

Flagi przyjmują wartość 1, gdy ogłoszenie deklaruje cechę, oraz 0, gdy jej nie
deklaruje. W API i formularzu użytkownik wybiera **Tak**, **Nie** albo
**Nie wiem**. „Nie wiem” jest wysyłane jako `null` i traktowane jak brak
deklaracji (0), więc model nie zakłada cechy, której użytkownik nie potwierdził.

Wartości `transmission` są ujednolicane do postaci z danych, np.
`Napęd na przednie koła` → `Na przednie koła`. Dzięki temu starsze żądania API
nie trafiają w nieznaną kategorię.

## Algorytm

Model to `lightgbm.LGBMRegressor` trenowany na `log1p(price_pln)`. Predykcja jest
odwracana przez `expm1` i przycinana do co najmniej 1 PLN. Kategorie są
przekazywane do LightGBM jako `pandas.Categorical`; artefakt zapisuje mapę
kategorii, dzięki czemu runtime nie musi dopasowywać kodowania od nowa.

Parametry treningu:

| Parametr | Wartość |
|---|---:|
| `learning_rate` | 0,03 |
| `num_leaves` | 63 |
| `min_child_samples` | 20 |
| `subsample` | 0,8 |
| `colsample_bytree` | 0,8 |
| `reg_lambda` | 1,0 |
| `max_cat_threshold` | 64 |
| `cat_smooth` | 10,0 |
| `n_estimators` | do 8000, wybór przez early stopping |
| `random_state` | 42 |

Early stopping działa na zbiorze kalibracyjnym (150 rund bez poprawy). W
ostatnim treningu wybrano 2192 iteracje.

## Metryki

Wynik na teście (30 555 rekordów):

| Metryka | Wartość |
|---|---:|
| MAE | 8 857,86 PLN |
| RMSE | 26 909,78 PLN |
| R² | 0,9246 |
| MAPE | 14,66% |
| pokrycie przedziału (nominalne 0,80) | 0,806 |
| średnia szerokość przedziału | 25 485,87 PLN |
| mediana szerokości przedziału | 17 686,08 PLN |

Dla porównania model odniesienia Ridge na 12 cechach osiąga na tym samym
podziale MAE 14 274,89 PLN, RMSE 38 889,94 PLN, R² 0,8426 i MAPE 24,32%.
LightGBM poprawia więc MAPE o ok. 9,7 p.p. i MAE o ok. 38%.

Trzy niezależne podziały danych (ziarna 42, 7 i 2026) dają średnie MAPE
14,83% ± 0,31, MAE 8 775 PLN i RMSE 25 314 PLN. Wynik nie jest więc efektem
jednego korzystnego podziału.

## Przedział niepewności

Przedział jest wyznaczany metodą split conformal w skali `log1p`, osobno dla
pięciu pasm prognozowanej ceny:

| Pasmo prognozy | Kwantyl reszt w log-space |
|---|---:|
| < 15 000 PLN | 0,392 |
| 15 000–30 000 PLN | 0,229 |
| 30 000–60 000 PLN | 0,176 |
| 60 000–120 000 PLN | 0,152 |
| ≥ 120 000 PLN | 0,166 |

Dla prognozy punktowej `ŷ` granice wynoszą:

```text
lower = max(1, expm1(log1p(ŷ) - q))
upper = expm1(log1p(ŷ) + q)
```

Szczegóły, pokrycie w pasmach i porównanie z modelem Ridge opisuje
[docs/interval.md](interval.md).

## Artefakt

Plik `models/price-lightgbm.joblib` zawiera:

- `pipeline` — model LightGBM z mapą kategorii i domyślnymi wartościami,
- `interval_calibrator` — `MondrianLogConformalCalibrator`,
- `features`, `numeric_features`, `categorical_features` — kontrakt cech.

Manifest `models/manifest.json` zawiera m.in. `model_version = lgbm-used-v1`,
`method = lightgbm_log_target`, `target_transform = log1p`, listę cech,
`interval_method = split_conformal_mondrian_log_price_band`, pokrycie 0,8 i
metryki testu.

Historyczny artefakt Ridge znajduje się w `models/experiments/price-ridge.joblib`.

## Trening

```powershell
python scripts/train_model.py data/processed/full-2026-11-01.csv `
  --output-dir models --coverage 0.8
```

Skrypt:

1. wczytuje i waliduje przetworzony CSV,
2. filtruje `new_used = Używane` i uzupełnia brakujące `gearbox` wartością
   `Nieznana`,
3. dzieli dane na trening, kalibrację i test,
4. trenuje LightGBM z early stopping,
5. dopasowuje kalibrator przedziału na kalibracji,
6. liczy metryki na teście i zapisuje artefakt, manifest oraz
   `results/production/training-metrics.json`.

Bez `--force` skrypt nie nadpisuje istniejących plików.

## Ograniczenia

- Jedna migawka danych i ceny ofertowe, a nie transakcyjne.
- Brak informacji o stanie technicznym poza flagami z ogłoszenia.
- Część ogłoszeń ma nierealistycznie niskie ceny; takich przypadków nie da się
  przewidzieć na podstawie samych parametrów auta.
- Przedział jest warunkowany pasmem prognozy, a nie pełnym zestawem cech.
- Model nie jest walidowany na kolejnych migawkach czasowych.
