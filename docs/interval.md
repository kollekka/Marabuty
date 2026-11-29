# Przedział niepewności prognozy (R2)

## Cel

Prognoza ceny ma być przedstawiana z przedziałem, a nie jako jedna liczba
(R2). Dokument opisuje metodę kalibracji, poziom pokrycia, sposób walidacji
na pełnym zbiorze aut `Używane` oraz kontrakt artefaktu, który odczytuje
`PredictionRuntime`.

## Wybrana metoda

**Split conformal na bezwzględnych resztach w skali `log1p(price_pln)`.**

1. Pipeline Ridge uczy się wyłącznie na zbiorze treningowym.
2. Na osobnym zbiorze kalibracyjnym liczymy reszty
   `r_i = |log1p(y_i) - log1p(ŷ_i)|`.
3. Dla nominalnego pokrycia `1 - α` wyznaczamy skorygowany skończoną próbą
   kwantyl rzędu `ceil((n + 1) · (1 - α))`. Jeśli rząd przekracza `n`,
   używamy największej reszty.
4. Przedział dla prognozy punktowej `ŷ`:

```text
log1p(lower) = log1p(ŷ) - q
log1p(upper) = log1p(ŷ) + q
```

Przedział jest symetryczny w logarytmie ceny, więc jest multiplikatywny w
PLN. Granice są dodatnie i zawsze zawierają prognozę punktową.

### Uzasadnienie

- Cena jest silnie skośna i dodatnia; logarytm stabilizuje wariancję i daje
  granice dodatnie bez ręcznego obcinania do zera.
- Metoda conformal ma gwarancję pokrycia przy skończonej próbie i nie
  zakłada konkretnego rozkładu reszt.
- Kalibracja korzysta z osobnego zbioru, więc test ewaluacyjny nie wpływa
  na szerokość przedziału.
- Kwantyl reszt jest globalny, co jest proste do opisania i odtworzenia;
  wersja z cechami (`feature_frame`) pozostaje możliwym rozszerzeniem.

Nominalne pokrycie w artefakcie referencyjnym: **0,90**. Wartość jest zapisana
w manifeście jako `interval_coverage`; metoda jako `interval_method =
"split_conformal_log_residual"`.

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
empirycznego i szerokości przedziału. `scripts/train_model.py` dodatkowo
sprawdza, że wszystkie granice są skończone i dodatnie oraz że przedział
zawiera prognozę.

Pipeline produkcyjny dodaje standaryzację cech liczbowych
(`StandardScaler`) przed Ridge. Bez niej współczynnik roku w połączeniu z
rzadkimi markami potrafił ekstrapolować prognozę do wartości rzędu 100 mln
PLN. Historyczne wyniki Lab 4 pozostają policzone bez skalera, żeby nie
zmieniać zapisanych metryk.

## Wynik na pełnym zbiorze

Dane: `data/processed/full-2026-11-01.csv` (228 318 rekordów, 203 698 aut
`Używane`), migawka `otomoto-2026-11-01`. Model: `ridge-used-v1`.

| Metryka | Wartość |
|---|---:|
| MAE | 14 241,77 PLN |
| RMSE | 38 676,52 PLN |
| R² | 0,8443 |
| MAPE | 24,30% |
| pokrycie nominalne | 0,90 |
| pokrycie empiryczne na teście | 0,8997 |
| średnia szerokość przedziału | 67 028,82 PLN |
| mediana szerokości przedziału | 43 090,11 PLN |

Pełny wiersz wyniku znajduje się w
`results/model-evaluation/otomoto-2026-11-01/ridge-used-v1.csv`, a metadane i
te same metryki w `models/manifest.json`. Interwał spełnia R2; R6 nadal nie
jest spełnione w zakresie MAPE (24,30% wobec progu ok. 15%). Szerokość
przedziału pokazuje, że przy jednej migawce i obecnym zestawie cech wycena
pozostaje orientacyjna.

## Odtworzenie

Wymagany jest pełny przetworzony plik z `scripts/prepare_data.py` (zadanie #6)
oraz zainstalowane zależności z `requirements.txt`.

```powershell
python scripts/train_model.py data/processed/full-2026-11-01.csv `
    --model-dir models `
    --data-version otomoto-2026-11-01 `
    --model-version ridge-used-v1 `
    --coverage 0.9 --seed 42
```

Skrypt wypisuje metryki, zapisuje atomowo `models/price-ridge.joblib` i
`models/manifest.json` oraz podsumowanie CSV. Ponowne uruchomienie z tym
samym `model_version` zastępuje artefakt; nową wersję należy oznaczyć nowym
`model_version`.

## Kontrakt artefaktu

`models/price-ridge.joblib` jest mapą:

```python
{"pipeline": <Pipeline>, "interval_calibrator": <LogResidualIntervalCalibrator>}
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
`input_sha256`, `training_rows`, `metrics`, `interval_metrics` itd.) służą
odtwarzalności i walidacji z #11.

## Ograniczenia

- Jedna migawka danych i jedna wersja modelu; brak walidacji na innym okresie.
- Globalny kwantyl reszt nie różnicuje szerokości według marki, modelu ani
  roku. Przedział dla drogich i rzadkich aut może być zbyt wąski lub zbyt
  szeroki.
- Test ma 30 555 obserwacji, więc pokrycie empiryczne jest stabilniejsze niż
  na próbce 25 rekordów, ale nadal dotyczy tylko tej migawki.
- Model punktowy nie spełnia progu MAPE z R6; przedział nie zastępuje
  poprawy jakości prognozy punktowej.
