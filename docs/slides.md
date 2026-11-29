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

- R1 — cena w PLN w kilka sekund (T-10: mediana 1,501 s)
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

# Ridge bije baseline, ale próg 15% MAPE nie jest spełniony

**Nie jest najdokładniejszy: las losowy i HGB mają niższe MAE, ale MAPE 21,7–22,1% nadal przekracza próg.**

![w:820](slides-assets/chart-model-mae.png)

| Metryka | Ridge | Baseline |
|---|---:|---:|
| MAE | 14 049 PLN | 31 392 PLN |
| MAPE | 24,5% | 67,2% |
| Przedział 80% | pokrycie 0,802 (artefakt 70/15/15) | — |

Las losowy i HistGradientBoosting: MAE 12,8–12,9 tys. PLN, MAPE 21,7–22,1%. Ridge wybrano za interpretowalność.

---

# Jedna ścieżka, jawne błędy i brak ukrytego fallbacku

**Skrócona ścieżka sukcesu z diagramu sekwencji Lab 5.**

`Formularz React → FastAPI /predict + Pydantic → PredictionRuntime → Ridge + kalibrator → porównanie ceny → JSON`

- artefakt: `ridge-used-v1`, `price-ridge.joblib` + `manifest.json`
- błędy: `400`, `422`, `503 model_not_ready`, `500 prediction_failed`
- brak zapisu wyceny w MVP (ADR-001); brak ceny zastępczej

Źródło: `docs/diagrams/sequence.mmd`.

---

# Demo działa end-to-end i bezpiecznie odrzuca błąd

**Toyota Corolla 2020: 70 112,82 PLN; przedział 53 302,70–86 922,94 PLN; `around_estimate`.**

![w:760](slides-assets/frontend-result.png)

- 89 passed (`pytest`, 15,31 s)
- mediana CLI 1,501 s (5 powtórzeń, T-10)
- pokrycie przedziału 0,802 przy nominalnym 0,8
- błędne wejście: kod 1, komunikat `model: Field required`, brak pliku
- UI zaokrągla 70 112,82 do 70 113 zł; JSON zachowuje grosze

---

# Model porządkuje oferty, ale nie zastępuje wyceny eksperta

**Rok produkcji dominuje (39–62%), ale ranking nie dowodzi przyczynowości.**

![w:820](slides-assets/chart-feature-importance.png)

Co wiemy: wszystkie modele biją baseline; przedział ma pokrycie 0,802.

Granice: MAPE 24,3–24,5% > 15%; jedna migawka; ceny ofertowe; przedział globalny może nie obejmować skrajnych aut.

---

# Każdy zakres ma dowód w repozytorium

| Osoba | Zakres | Dowód |
|---|---|---|
| Adrian Świeca | dane, walidacja, testy, audyt | `docs/tests.md`, `tests/` |
| Kacper Stopa | metoda, ocena, demo, odbiór | `results/`, `docs/presentation.md` |
| Bartłomiej Taper | interfejs, CI, pomiar, wydanie | `frontend/`, `scripts/benchmark.py`, tag `v1.0.0` |

AI: wsparcie redakcji, kodu i slajdów. Wszystkie liczby z zapisanych wyników.

Repozytorium: <https://github.com/kollekka/Marabuty>
