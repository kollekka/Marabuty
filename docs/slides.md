---
marp: true
theme: default
paginate: true
size: 16:9
title: Marabuty — orientacyjna wycena samochodu
description: Prezentacja projektu Marabuty, wersja v1.0.0
---

<!--
Źródło treści prezentacji. Plik PPTX buduje scripts/build_slides.py.
Wszystkie liczby pochodzą z results/ i docs/; nie dodawać liczb bez dowodu.
-->

# Cena auta to nie jedna liczba

**Problem:** kupujący potrzebuje orientacyjnego zakresu i oceny oferty, a nie pozornej precyzji.

- R1 — cena w PLN w kilka sekund (T-10: mediana 1,257 s)
- R2 — przedział niepewności
- R3 — poniżej / w granicach / powyżej prognozy

**Demo:** Toyota Corolla 2020, 65 000 km, cena ofertowa 64 000 PLN.

Zespół: Adrian Świeca · Kacper Stopa · Bartłomiej Taper · v1.0.0

---

# 203 698 aut z jednej migawki

**Model uczy się na cenach ofertowych, nie transakcyjnych.**

| Element | Wartość |
|---|---|
| Eksport źródłowy | 233 040 rekordów, 103 kolumny |
| Po czyszczeniu | 228 318 rekordów, 81 kolumn |
| Zakres modelu | 203 698 aut `Używane` |
| Podział 70/15/15 | 142 588 / 30 555 / 30 555 |
| Próbka techniczna | 25 rekordów |

![w:900](slides-assets/chart-data-split.png)

Ograniczenie: jedna migawka 2026-11-01, ceny ofertowe, brak historii cen.

---

# LightGBM bije baseline i spełnia próg 15% MAPE

**Model produkcyjny łączy parametry auta z flagami stanu i historii z ogłoszenia.**

![w:820](slides-assets/chart-model-mae.png)

| Metryka | LightGBM | Baseline |
|---|---:|---:|
| MAE | 8 858 PLN | 31 392 PLN |
| MAPE | 14,7% | 67,2% |
| Przedział 80% | pokrycie 0,806 | — |

W porównaniu na 12 cechach Ridge, las losowy i HistGradientBoosting miały MAPE 21,7–24,5%. LightGBM z 17 cechami obniża MAPE do 14,66%.

---

# Jedna ścieżka, jawne błędy i brak ukrytego fallbacku

**Skrócona ścieżka sukcesu z diagramu sekwencji Lab 5.**

`Formularz React → FastAPI /predict + Pydantic → PredictionRuntime → LightGBM + kalibrator → porównanie ceny → JSON`

- artefakt: `lgbm-used-v1`, `price-lightgbm.joblib` + `manifest.json`
- błędy: `400`, `422`, `503 model_not_ready`, `500 prediction_failed`
- brak zapisu wyceny w MVP (ADR-001); brak ceny zastępczej

Źródło: `docs/diagrams/sequence.mmd`.

---

# Demo działa end-to-end i bezpiecznie odrzuca błąd

**Toyota Corolla 2020: 71 547,45 PLN; przedział 61 257,85–83 565,38 PLN; `around_estimate`.**

![w:760](slides-assets/frontend-result.png)

- 90 passed (`pytest`)
- mediana CLI poniżej 2 s (5 powtórzeń, T-10)
- pokrycie przedziału 0,806 przy nominalnym 0,8
- błędne wejście: kod 1, komunikat `model: Field required`, brak pliku
- UI zaokrągla 71 547,45 do 71 547 zł; JSON zachowuje grosze

---

# Model porządkuje oferty, ale nie zastępuje wyceny eksperta

**Rok produkcji dominuje (52%), ale ranking nie dowodzi przyczynowości.**

![w:820](slides-assets/chart-feature-importance.png)

Co wiemy: model bije baseline; przedział ma pokrycie 0,806; MAPE 14,66%.

Granice: jedna migawka; ceny ofertowe; przedział zależy od pasma ceny; wynik nie jest wyceną rzeczoznawcy.

---

# Każdy zakres ma dowód w repozytorium

| Osoba | Zakres | Dowód |
|---|---|---|
| Adrian Świeca | dane, walidacja, testy, audyt | `docs/tests.md`, `tests/` |
| Kacper Stopa | metoda, ocena, demo, odbiór | `results/`, `docs/presentation.md` |
| Bartłomiej Taper | interfejs, CI, pomiar, wydanie | `frontend/`, `scripts/benchmark.py`, tag `v1.0.0` |

Wszystkie liczby pochodzą z zapisanych wyników w repozytorium.

Repozytorium: <https://github.com/kollekka/Marabuty>
