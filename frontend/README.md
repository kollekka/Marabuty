# Frontend — wycena używanego samochodu

React + Vite. Formularz realizuje UC-01 z `docs/architecture.md`:

- zbiera wymagane i opcjonalne parametry auta oraz `asking_price_pln`,
- podpowiada wartości pól (marki, paliwo, napęd, nadwozie, województwo)
  przez `datalist` i krótkie opisy pod polami,
- waliduje pola przed wysłaniem i pokazuje błędy przy konkretnym polu,
- wysyła `POST /predict` do FastAPI,
- pokazuje prognozę, przedział, ocenę oferty i wersje artefaktów,
- obsługuje błędy `400`, `422`, `500`, `503` oraz brak połączenia z API,
- nie zawiera logowania, historii wycen ani zapisu danych.

## Uruchomienie

W katalogu głównym repozytorium:

```powershell
python -m uvicorn app.main:app --reload
```

W drugim terminalu:

```powershell
cd frontend
npm install
npm run dev
```

Aplikacja działa na `http://localhost:5173`. Proxy Vite przekazuje `/predict`
do `http://127.0.0.1:8000`, więc nie trzeba konfigurować CORS.

Jeśli API działa pod innym adresem, ustaw `VITE_API_BASE_URL` w `.env.local`:

```text
VITE_API_BASE_URL=http://127.0.0.1:8000
```

API domyślnie dopuszcza CORS dla `http://localhost:5173` i
`http://127.0.0.1:5173`; inną listę ustawia zmienna `CORS_ORIGINS` po stronie
backendu.

## Testy i build

```powershell
npm test
npm run build
```

Testy sprawdzają walidację formularza i mapowanie danych do kontraktu API.
Build trafia do `frontend/dist/`.
