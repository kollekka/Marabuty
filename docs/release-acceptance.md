# Odbiór wersji v1.0.0

Pełny protokół z tabelą wyników jest w Issue: <https://github.com/kollekka/Marabuty/issues/23>.

| Element | Wartość |
|---|---|
| Tag | `v1.0.0` (annotated) |
| Commit taga | `980de3c6360d054d7df1a313eb45bd548ca3b988` |
| Data odbioru | 2026-11-29 |
| Odbiór | B (Kacper Stopa); tag utworzony w roli C (wydanie) |
| Katalog | nowy, tymczasowy `projekt-odbior-v1.0.0-b5`, poza repozytorium roboczym |
| Środowisko | Windows 11 10.0.26300, Python 3.10.6, pytest 9.2.0, pandas 2.3.3, scikit-learn 1.7.2, fastapi 0.162.5 |
| Wynik | **przyjęta**, bez blokad; tag niezmieniony |

## 1. Clone i hash

```powershell
git clone --branch v1.0.0 --single-branch https://github.com/kollekka/Marabuty.git projekt-odbior-v1.0.0-b5
cd projekt-odbior-v1.0.0-b5
git rev-parse HEAD
git rev-parse 'v1.0.0^{commit}'
```

Oba polecenia zwróciły `980de3c6360d054d7df1a313eb45bd548ca3b988`. `git describe --tags --exact-match` zwróciło `v1.0.0`.

## 2. Instalacja i testy

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest tests -q
```

Instalacja zakończyła się kodem 0. Testy: **89 passed**, 25 warnings, 29,18 s.

Wystąpiło `InconsistentVersionWarning`: artefakt zapisano w scikit-learn 1.9.1, a środowisko ma 1.7.2. Ostrzeżenie nie blokuje odbioru, bo wynik i przedział są identyczne z zapisem w tagu. W przyszłym wydaniu warto przypiąć wersję biblioteki.

## 3. Poprawny przypadek

Polecenie ze scenariusza (`--output results/lab8/demo-02.json`) w świeżym klonie wskazuje plik, który już istnieje w tagu; CLI zgodnie z kontraktem odmawia nadpisania. Do odbioru użyto nowej nazwy:

```powershell
python -m src.main --input data/test/forecast-request.json `
  --output results/odbior/demo-odbior.json
```

Otrzymano kod 0:

| Pole | Wartość |
|---|---|
| `estimated_price_pln` | 70 112,81807144648 PLN |
| `prediction_interval_pln` | 53 302,70068944387–86 922,9354534491 PLN |
| `comparison` | `around_estimate` |
| `currency` | `PLN` |
| `model_version` | `ridge-used-v1` |
| `data_version` | `otomoto-2026-11-01` |

Wynik jest identyczny z `results/lab8/demo-02.json` we wszystkich polach wyniku i wejścia; różni się tylko `generated_at`.

## 4. Błędny przypadek

```powershell
python -m src.main --input data/test/forecast-request-bad.json `
  --output results/odbior/demo-bad-odbior.json
```

Kod **1**, komunikat:

```text
ERROR: Niepoprawne dane wejściowe: model: Field required
```

Plik `results/odbior/demo-bad-odbior.json` nie powstał. Brak ceny zastępczej jest zgodny ze scenariuszem.

## 5. Tabela odbioru

| Krok | Polecenie | Oczekiwany wynik | Otrzymany wynik | Brak w instrukcji |
|---|---|---|---|---|
| Clone tagu | `git clone --branch v1.0.0 --single-branch ...` | HEAD = commit taga | `980de3c...` = `980de3c...` | — |
| Instalacja | `python -m venv .venv`, `pip install -r requirements.txt -r requirements-dev.txt` | kod 0 | kod 0 | — |
| Testy | `python -m pytest tests -q` | 89 passed | 89 passed, 29,18 s | Ostrzeżenie o wersji scikit-learn; nie blokuje |
| Poprawny przypadek | CLI z nową nazwą wyniku | kod 0, 70 112,82 PLN, przedział, `around_estimate` | dokładnie tak | Główne polecenie scenariusza wskazuje istniejący `demo-02.json`; potrzebna nowa nazwa |
| Błędny przypadek | CLI z wejściem bez `model` | kod 1, komunikat, brak pliku | kod 1, `model: Field required`, brak pliku | — |
| Tag | `git rev-parse HEAD` vs `git rev-parse 'v1.0.0^{commit}'` | równy hash | równy hash | — |

## 6. Wniosek

Wersja `v1.0.0` przechodzi odbiór w nowym katalogu: instaluje się według README, testy przechodzą, poprawny przypadek daje oczekiwany wynik w PLN, a błędny kończy się kodem 1 bez pliku i bez ceny zastępczej. Brak blokad. Tag pozostaje na commicie `980de3c6360d054d7df1a313eb45bd548ca3b988`; nie był przesuwany po odbiorze.

Protokół zapisany po utworzeniu taga nie jest częścią tagu — to celowe, żeby nie zmieniać wersji po odbiorze.
