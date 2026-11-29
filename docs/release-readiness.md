# Gotowość wydania i wkład zespołu

Dokument prowadzi `Hjartlos` (Bartłomiej Taper) i zbiera kontrolę gotowości, decyzję o wydaniu oraz materiał do sekcji wkładu w raporcie. Nie zastępuje [raportu](report.md), [testów](tests.md) ani [scenariusza prezentacji](presentation.md).

## 1. Kontrola gotowości

Sprawdzono na `main` w wersji bazowej `c01c7f5`, na komputerze używanym do pokazu (Windows 11, Python 3.9.13, artefakt `ridge-used-v1`). Prezentowana wersja to tag `v1.0.0`; dokładny hash taga jest w Issue odbioru i w opisie wydania, nie w tym pliku.

| Kontrola | Wynik | Dowód |
|---|---|---|
| `git status` | brak zmian w plikach śledzonych; poza repo pozostają lokalne `.idea/` i `Karta_projektu (2).txt` | `git status --short` |
| Testy backendu | **89 passed** | `python -m pytest -q` |
| Testy frontendu | **10 passed** | `npm test` w `frontend/` |
| Build frontendu | kod 0 | `npm run build` w `frontend/` |
| Główny przepływ CLI | kod 0; prognoza 70 112,82 PLN, przedział 53 302,70–86 922,94 PLN, `around_estimate`, `currency = PLN` | `python -m src.main --input data/test/forecast-request.json --output <temp>` |
| CI na `main` | success | [run 46308585707](https://github.com/kollekka/Marabuty/actions/runs/46308585707) |
| Demo wersji | tag `v1.0.0`; poprawny i błędny przypadek opisane w [prezentacji](presentation.md) | `docs/presentation.md`, Issue odbioru |

Błędy blokujące demonstrację: **nie wykryto**. Znany problem #20 (JSON z BOM) nie blokuje scenariusza, bo wejście demo jest zapisane bez BOM; poprawka jest w PR #24.

## 2. Naprawy blokujące pokaz

Nie wykryto błędów blokujących główną operację. Poprawka #20 jest zmianą jakości interfejsu, nie warunkiem pokazu.

## 3. Wkład zespołu

`git shortlog -sn --all` nie jest rankingiem wkładu: część pracy scalono przez PR, a część powstała w parach. Poniżej rezultaty i dowody; bez surowych adresów e-mail.

| Osoba | Rezultat | Dowody |
|---|---|---|
| `kollekka` (Adrian Świeca) | dane, walidacja, konfiguracja; plan testów T-01–T-06; przegląd dokumentacji | `src/data_loader.py`, `scripts/prepare_data.py`, `scripts/quality_checks.py`, `tests/test_calculation.py`, [PR #14](https://github.com/kollekka/Marabuty/pull/14), [PR #21](https://github.com/kollekka/Marabuty/pull/21) |
| `MrKabas` (Kacper Stopa) | metoda, kalibrator, trening, jakość, test integracyjny T-07–T-09, odbiór wersji | `src/method.py`, `scripts/train_model.py`, `app/interval.py`, `scripts/compare_lab4_quality.py`, `tests/test_integration.py`, [PR #16](https://github.com/kollekka/Marabuty/pull/16), [PR #17](https://github.com/kollekka/Marabuty/pull/17), [PR #19](https://github.com/kollekka/Marabuty/pull/19) |
| `Hjartlos` (Bartłomiej Taper) | interfejs API/CLI, formularz React, walidacja treningowa, CI, pomiar, dokumentacja użytkowa, wydanie i tag | `src/main.py`, `frontend/`, `scripts/validate_training_data.py`, `.github/workflows/check.yml`, `scripts/benchmark.py`, `docs/user-guide.md`, `docs/tests.md`, tag `v1.0.0`, [PR #24](https://github.com/kollekka/Marabuty/pull/24), [PR #25](https://github.com/kollekka/Marabuty/pull/25) |

Sekcja 8 raportu ma rezultaty dla wszystkich trzech osób. Nagłówki ról zastąpiono nazwami, żeby wkład był czytelny bez mapowania A/B/C.

## 4. Wydanie i tag

Tag `v1.0.0` istnieje i wskazuje wersję zaprezentowaną w raporcie; nie jest przesuwany. Opis wydania: <https://github.com/kollekka/Marabuty/releases/tag/v1.0.0>. Zmiany dokumentacyjne po tagu (ten plik, linki README, nazwy w sekcji wkładu) są opisane jako różnica po wydaniu, a nie część tagu.

Jeżeli po scaleniu PR zmieni się kod, zależności lub dane, wymagany jest nowy tag (np. `v1.0.1`) i ponowne testy. Kolejność:

```powershell
git status
git rev-parse HEAD
python -m pytest -q
git tag -a v1.0.1 -m "Wersja do prezentacji projektu"
git rev-parse "v1.0.1^{commit}"
git push origin v1.0.1
```

## 5. Opis wydania

Opis wydania został opublikowany dla tagu `v1.0.0`: <https://github.com/kollekka/Marabuty/releases/tag/v1.0.0>.

Zakres działający: CLI i API zwracają prognozę ceny ofertowej w PLN, przedział niepewności i etykietę oferty; formularz React obsługuje ten sam kontrakt; testy i CI są zielone.

Polecenie główne:

```powershell
python -m src.main --input data/test/forecast-request.json `
  --output results/odbior/demo-odbior.json
```

Punkt wejścia: [README](../README.md), [raport](report.md), [przewodnik użytkownika](user-guide.md), [testy](tests.md).

Znane ograniczenia: jedna migawka cen ofertowych, brak cen transakcyjnych i historii zmian; MAPE powyżej progu 15%; artefakt zapisany w innej wersji scikit-learn niż lokalne środowisko (ostrzeżenie, nie blokuje).

Zadania po dyskusji: utworzyć po próbie prezentacji, z osobą odpowiedzialną i warunkiem zakończenia; nie zamykać ich bez dowodu.

## 6. Status zadań

| Zadanie | Status | Dowód |
|---|---|---|
| Kontrola gotowości | wykonane | tabela w sekcji 1 |
| Naprawy blokujące | nie wykryto | sekcja 2 |
| README jako punkt wejścia | wykonane | `README.md` |
| Sprawdzenie wkładu | wykonane | sekcja 3 |
| Tag prezentowanej wersji | istnieje `v1.0.0`; nieprzesuwany | Issue #23 |
| Opis wydania | opublikowany | [Release v1.0.0](https://github.com/kollekka/Marabuty/releases/tag/v1.0.0) |
| Poprawka BOM | PR #24, oczekuje na scalenie | [PR #24](https://github.com/kollekka/Marabuty/pull/24) |
| Odbiór wersji | Issue #23 zamknięte | [Issue #23](https://github.com/kollekka/Marabuty/issues/23) |
