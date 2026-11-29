# Przedział niepewności prognozy (R2)

## Cel

Prognoza ceny ma być przedstawiana z przedziałem, a nie jako jedna liczba
(R2). Dokument opisuje metodę kalibracji, poziom pokrycia, sposób walidacji
na pełnym zbiorze aut `Używane` oraz kontrakt artefaktu, który odczytuje
`PredictionRuntime`.

## Wybrana metoda

**Split conformal na bezwzględnych resztach w PLN.**

1. Pipeline Ridge uczy się wyłącznie na zbiorze treningowym.
2. Na osobnym zbiorze kalibracyjnym liczymy reszty
   `r_i = |y_i - ŷ_i|` w PLN.
3. Dla nominalnego pokrycia `coverage` wyznaczamy górny kwantyl reszt
   (`numpy.quantile(..., method="higher")`).
4. Przedział dla prognozy punktowej `ŷ`:

```text
lower = max(1 PLN, ŷ - q)
upper = ŷ + q
```

Granice są dodatnie i zawsze zawierają prognozę punktową. Metoda jest prosta
do opisania i odtworzenia, a jej pokrycie można sprawdzić bez założeń o
rozkładzie reszt.

### Uzasadnienie wyboru

- Split conformal ma gwarancję pokrycia przy skończonej próbie i nie zakłada
  konkretnego rozkładu reszt.
- Kalibracja korzysta z osobnego zbioru, więc test ewaluacyjny nie wpływa
  na szerokość przedziału.
- Przedział w PLN jest bezpośrednio czytelny dla użytkownika i nie wymaga
  odwracania transformacji `log1p` na granicach.
- Nominalne pokrycie **0,8** jest kompromisem: przy niższym pokryciu
  przedział jest węższy, ale częściej nie obejmuje rzeczywistej ceny.
  Wartość jest parametrem `--coverage` i manifestu, więc można ją zmienić
  bez zmiany kodu.

## Podział danych i brak wycieku

Skrypt `scripts/train_model.py` dzieli pełny przetworzony zbiór aut
`Używane` na trzy części (ziarno 42):

| Część | Udział | Liczba wierszy |
|---|---:|---:|
| trening | 70% | 142 588 |
| kalibracja | 15% | 30 555 |
| test | 15% | 30 555 |

Pipeline widzi wyłącznie trening. Kwantyl reszt powstaje wyłącznie na
kalibracji. Test służy tylko do raportowania metryk punktowych, pokrycia
empirycznego i szerokości przedziału. `src/model.py` dodatkowo sprawdza, że
granice są skończone i dodatnie oraz że przedział zawiera prognozę.

Pipeline produkcyjny używa `StandardScaler` dla cech liczbowych, Ridge
`alpha=1.0` i `log1p(price_pln)`. Standaryzacja stabilizuje współczynniki
przy rzadkich markach i dużym zakresie roku.

## Wynik na pełnym zbiorze

Dane: przetworzony `data/processed/full-2026-11-01.csv` (228 318 rekordów,
203 698 aut `Używane`), migawka `otomoto-2026-11-01`. Model:
`ridge-used-v1`.

| Metryka | Wartość |
|---|---:|
| MAE | 14 274,89 PLN |
| RMSE | 38 889,94 PLN |
| R² | 0,8426 |
| MAPE | 24,32% |
| pokrycie nominalne | 0,80 |
| pokrycie empiryczne na teście | 0,8023 |
| średnia szerokość przedziału | 33 046,71 PLN |

Wynik pochodzi z `results/lab6/training-metrics.json` i jest powtórzony w
`models/manifest.json`. Przedział spełnia R2: jest skończony, dodatni,
zawiera prognozę punktową i ma zmierzone pokrycie na pełnym zbiorze. R6 nadal
nie jest spełnione w zakresie MAPE (24,32% wobec progu ok. 15%). Szerokość
przedziału pokazuje, że przy jednej migawce i obecnym zestawie cech wycena
pozostaje orientacyjna.

## Odtworzenie

Wymagany jest pełny przetworzony plik z `scripts/prepare_data.py` (zadanie #6)
oraz zainstalowane zależności z `requirements.txt`.

```powershell
python scripts/train_model.py data/processed/full-2026-11-01.csv `
    --output-dir models --coverage 0.8
```

Skrypt nie nadpisuje istniejącego artefaktu bez `--force`. Aby zapisać nową
wersję bez ryzyka nadpisania, użyj innego katalogu:

```powershell
python scripts/train_model.py data/processed/full-2026-11-01.csv `
    --output-dir models/candidate --coverage 0.8
```

## Kontrakt artefaktu

`models/price-ridge.joblib` jest mapą:

```python
{"pipeline": <Pipeline>, "interval_calibrator": <SplitConformalCalibrator>}
```

Kalibrator udostępnia:

```python
predict_interval(point_prediction_pln, feature_frame) -> (lower_pln, upper_pln)
```

`feature_frame` jest przyjmowany dla zgodności z kontraktem, ale obecna
metoda nie zależy od cech. Manifest zawiera wymagane przez runtime pola:
`model_version`, `data_version`, `method`, `target_transform="log1p"`,
`features` w kolejności `MODEL_FEATURES`, `scope="Używane"`,
`interval_method` i `interval_coverage`. Pola dodatkowe (`trained_at`,
`input_sha256`, `training_rows`, `metrics` itd.) służą odtwarzalności i
walidacji z #11.

## Ograniczenia

- Jedna migawka danych i jedna wersja modelu; brak walidacji na innym okresie.
- Globalny kwantyl reszt nie różnicuje szerokości według marki, modelu ani
  roku. Przedział dla drogich i rzadkich aut może być zbyt wąski lub zbyt
  szeroki.
- Test ma 30 555 obserwacji, więc pokrycie empiryczne jest stabilniejsze niż
  na próbce 25 rekordów, ale nadal dotyczy tylko tej migawki.
- Model punktowy nie spełnia progu MAPE z R6; przedział nie zastępuje
  poprawy jakości prognozy punktowej.
