# Przewodnik użytkownika — wycena używanego samochodu

Ten dokument opisuje codzienne użycie aplikacji: jakie dane przygotować, jak
wykonać wycenę i jak czytać wynik. Instalację i uruchomienie środowiska
opisuje [README](../README.md).

## Wymagane dane wejściowe

Wymagane są cztery cechy pojazdu i cena z ogłoszenia:

| Pole | Jednostka | Zakres / uwagi |
|---|---|---|
| Marka | — | np. Toyota |
| Model | — | np. Corolla; wersję można pominąć |
| Rok produkcji | rok | 1950–2027 |
| Przebieg | km | 0–2 000 000 |
| Cena ofertowa | PLN | 1 000–5 000 000 |

Pola techniczne są opcjonalne, ale poprawiają dokładność: pojemność silnika
(cm³, 500–8 000), moc (KM, 20–2 000), rodzaj paliwa, skrzynia biegów, napęd,
typ nadwozia i województwo. Brak opcjonalnego pola nie jest błędem — model
uzupełnia je na podstawie pozostałych danych.

Sekcja **Stan i historia** zawiera sześć pytań: uszkodzony, bezwypadkowy,
serwisowany w ASO, pierwszy właściciel, zarejestrowany w Polsce, importowany.
Dla każdego wybierz **Tak**, **Nie** albo **Nie wiem**. „Nie wiem” nie jest
traktowane jako „nie” — model dostaje wtedy brak deklaracji (0), tak samo jak
w danych treningowych.

## Wykonanie wyceny krok po kroku

1. Uruchom backend i frontend zgodnie z [README](../README.md).
2. Otwórz formularz pod adresem `http://127.0.0.1:5173`.
3. Wpisz markę i model. Możesz wybrać podpowiedź albo wpisać własną wartość.
4. Podaj rok produkcji i przebieg w kilometrach.
5. Uzupełnij znane dane techniczne. Nieznane pola pozostaw puste.
6. W sekcji **Stan i historia** zaznacz to, co wynika z ogłoszenia. Nie wiesz?
   Wybierz **Nie wiem**.
7. Wpisz cenę ofertową z ogłoszenia w PLN.
8. Kliknij **Wyceń samochód**.
9. Odczytaj prognozę, przedział i etykietę oceny oferty.

Formularz nie zapisuje historii wycen ani danych osobowych.

## Interpretacja wyniku

- **Prognozowana cena rynkowa** — punktowa prognoza ceny ofertowej w PLN.
- **Przedział** — orientacyjny zakres niepewności wokół prognozy. Szerokość
  rośnie razem z ceną auta: przy tanich samochodach jest węższy w PLN, a przy
  drogich szerszy.
- **Cena ofertowa** — wartość wpisana przez użytkownika.
- **Ocena oferty**:
  - `below_estimate` — cena poniżej dolnej granicy przedziału; oferta wygląda
    tanio względem prognozy,
  - `around_estimate` — cena mieści się w przedziale prognozy,
  - `above_estimate` — cena powyżej górnej granicy przedziału; oferta wygląda
    drogo względem prognozy.
- **Metoda i wersje** — `method`, `model_version` i `data_version` pozwalają
  powiązać wynik z konkretnym artefaktem i migawką danych.

Wynik dotyczy **cen ofertowych**, a nie transakcyjnych. Nie jest wyceną
rzeczoznawcy, poradą inwestycyjną ani prognozą zmian cen w czasie. Przed
decyzją sprawdź stan techniczny, historię pojazdu i warunki transakcji.

## Eksport wyniku do pliku

Ten sam przepływ można wykonać bez formularza:

```powershell
python -m src.main --input data/test/forecast-request.json `
  --output results/production/forecast.json
```

Plik zawiera parametry wejściowe, prognozę, przedział, jednostkę `PLN`,
metodę i wersje. Istniejący plik nie jest nadpisywany bez `--force`.

## Komunikaty błędów i reakcja

| Komunikat / kod | Znaczenie | Co zrobić |
|---|---|---|
| `400 invalid_json` | Treść żądania nie jest poprawnym JSON-em. | Popraw składnię JSON i wyślij ponownie. |
| `422 invalid_vehicle_input` | Brak pola, zły typ lub wartość poza zakresem. | Popraw wskazane pole; sprawdź jednostki (km, cm³, KM, PLN). |
| `503 model_not_ready` | Brak lub niezgodny artefakt modelu. | Sprawdź `models/price-lightgbm.joblib` i `models/manifest.json`; uruchom trening lub wskaż poprawny `MODEL_DIR`. |
| `500 prediction_failed` | Model nie zwrócił poprawnej prognozy. | Spróbuj ponownie; jeśli błąd się powtarza, zgłoś problem z parametrami wejściowymi. |
| Brak połączenia z API | Backend nie działa albo adres jest błędny. | Uruchom `python -m uvicorn app.main:app --port 8000` i sprawdź adres API. |
| CLI: `Plik wyniku już istnieje` | Ochrona przed nadpisaniem. | Wybierz inną ścieżkę albo dodaj `--force`, jeśli chcesz zastąpić plik. |

Błąd nie jest interpretowany jako cena `0`. Aplikacja nie pokazuje zastępczej
prognozy, jeśli danych nie da się przeliczyć.

## Ograniczenia

- Model uczy się na jednej migawce ogłoszeń z 2026-11-01.
- Ceny są ofertowe, nie transakcyjne.
- Model uwzględnia tylko cechy i deklaracje z formularza; nie weryfikuje
  stanu technicznego ani historii pojazdu.
- Prognoza ma charakter orientacyjny; przedział pokazuje niepewność, a nie
  gwarancję ceny.
