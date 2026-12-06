# Przedział niepewności prognozy (R2)

## Cel

Prognoza ceny jest przedstawiana z przedziałem, a nie jako jedna liczba.
Przedział pokazuje, jak mocno model może się mylić na danym poziomie
ufności, i pozwala ocenić, czy cena z ogłoszenia jest poniżej, w granicach czy
powyżej prognozy. Dokument opisuje metodę kalibracji, poziom pokrycia, wynik
na pełnym zbiorze aut `Używane` oraz kontrakt artefaktu.

## Metoda

Model produkcyjny LightGBM jest uczony na `log1p(price_pln)`. Z tego powodu
błąd modelu ma charakter względny, a nie stały w PLN. Przedział jest więc
liczony w skali logarytmicznej i dzielony na pięć pasm prognozowanej ceny.

Procedura:

1. Model jest dopasowany wyłącznie na zbiorze treningowym.
2. Na osobnym zbiorze kalibracyjnym liczymy reszty
   `r_i = |log1p(y_i) - log1p(ŷ_i)|`.
3. Dla każdego pasma prognozy wyznaczamy kwantyl reszt na poziomie `coverage`
   (`numpy.quantile(..., method="higher")`).
4. Granice dla prognozy punktowej `ŷ`:

```text
lower = max(1 PLN, expm1(log1p(ŷ) - q))
upper = expm1(log1p(ŷ) + q)
```

Pasma prognozy:

| Pasmo | Kwantyl reszt `q` |
|---|---:|
| < 15 000 PLN | 0,3919 |
| 15 000–30 000 PLN | 0,2443 |
| 30 000–60 000 PLN | 0,1828 |
| 60 000–120 000 PLN | 0,1553 |
| ≥ 120 000 PLN | 0,1685 |

Dzięki temu przedział taniego auta jest wąski w PLN, a drogiego szerszy.
Dolna granica nigdy nie spada poniżej 1 PLN, ale przy prognozie powyżej
kilku tysięcy złotych nie jest już sztucznie przycinana do jednej złotówki.

### Dlaczego nie jeden globalny kwantyl w PLN

Model odniesienia Ridge używał jednego kwantyla bezwzględnych reszt w PLN
(16 810,12 PLN). Taki przedział był za szeroki dla tanich aut i za wąski dla
drogich: pokrywał 93% przypadków poniżej 10 tys. zł, ale tylko 29% powyżej
150 tys. zł. Dla prognozy 9 000 PLN dawał przedział `1–25 810 PLN`, mimo że
błąd modelu w tej grupie jest znacznie mniejszy. Podejście pasmowe rozwiązuje
ten problem.

## Podział danych

Skrypt `scripts/train_model.py` dzieli pełny przetworzony zbiór aut `Używane`
na trzy części (ziarno 42):

| Część | Udział | Liczba wierszy |
|---|---:|---:|
| trening | 70% | 142 588 |
| kalibracja | 15% | 30 555 |
| test | 15% | 30 555 |

Kwantyle powstają wyłącznie na kalibracji. Test służy tylko do raportowania
pokrycia i szerokości przedziału, więc nie wpływa na jego kalibrację.

## Wynik na pełnym zbiorze

Model: `lgbm-used-v1`, dane `otomoto-2026-11-01`, 203 698 aut `Używane`.

| Pasmo prognozy | Pokrycie | Mediana szerokości | Pokrycie Ridge | Szerokość Ridge |
|---|---:|---:|---:|---:|
| < 10 tys. PLN | 0,75 | 5 794 PLN | 0,93 | 24 740 PLN |
| 10–20 tys. PLN | 0,80 | 9 140 PLN | 0,98 | 32 353 PLN |
| 20–40 tys. PLN | 0,81 | 12 575 PLN | 0,96 | 33 620 PLN |
| 40–80 tys. PLN | 0,82 | 19 712 PLN | 0,84 | 33 620 PLN |
| 80–150 tys. PLN | 0,80 | 32 395 PLN | 0,63 | 33 620 PLN |
| ≥ 150 tys. PLN | 0,79 | 71 704 PLN | 0,29 | 33 620 PLN |
| **razem** | **0,806** | **17 686 PLN** | **0,802** | **33 620 PLN** |

Nowy przedział ma podobne pokrycie nominalne 0,80, ale jest o połowę węższy
w medianie i po raz pierwszy działa sensownie w każdym paśmie ceny.
Dla aut droższych jest uczciwie szerszy, bo model popełnia tam większe błędy
w PLN.

## Przykłady

Predykcje modeli są różne, więc przykłady pokazują ten sam typ auta, a nie
dokładnie ten sam wiersz.

| Prognoza | Model Ridge: punkt / przedział | LightGBM: punkt / przedział |
|---|---|---|
| ok. 9 tys. PLN | 10 769 PLN / 1–27 579 PLN | 9 000 PLN / **6 081–13 319 PLN** |
| ok. 15 tys. PLN | 13 260 PLN / 1–30 070 PLN | 14 998 PLN / **10 135–22 195 PLN** |
| ok. 25 tys. PLN | 26 799 PLN / 9 989–43 610 PLN | 25 000 PLN / **19 580–31 920 PLN** |
| ok. 70 tys. PLN | 59 508 PLN / 42 698–76 318 PLN | 70 001 PLN / **59 934–81 759 PLN** |
| ok. 130 tys. PLN | 121 750 PLN / 104 939–138 560 PLN | 130 009 PLN / **109 843–153 877 PLN** |

## Kontrakt artefaktu

`models/price-lightgbm.joblib` jest mapą:

```python
{
    "pipeline": <LightGBMPriceModel>,
    "interval_calibrator": <MondrianLogConformalCalibrator>,
    "features": [...],
    "numeric_features": [...],
    "categorical_features": [...],
}
```

Kalibrator udostępnia:

```python
predict_interval(point_prediction_pln, feature_frame) -> (lower_pln, upper_pln)
```

`feature_frame` jest przyjmowany dla zgodności z kontraktem, ale obecna
metoda nie zależy od pojedynczych cech — wybiera kwantyl na podstawie
prognozy punktowej.

Manifest zawiera wymagane przez runtime pola: `model_version`,
`data_version`, `method`, `target_transform="log1p"`, `features` w kolejności
`MODEL_FEATURES`, `scope="Używane"`, `interval_method` i `interval_coverage`.
Pola dodatkowe (`trained_at`, `input_sha256`, `training_rows`, `metrics` itd.)
służą odtwarzalności i walidacji.

## Odtworzenie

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

## Ograniczenia

- Jedna migawka danych i jedna wersja modelu; brak walidacji na innym okresie.
- Kwantyl zależy tylko od pasma prognozy, a nie od marki, modelu czy roku.
  W obrębie pasma przedział może być zbyt wąski lub zbyt szeroki.
- Test ma 30 555 obserwacji, więc pokrycie jest stabilniejsze niż na małej
  próbce, ale nadal dotyczy tylko tej migawki.
- Przedział nie zastępuje poprawy jakości prognozy punktowej.
