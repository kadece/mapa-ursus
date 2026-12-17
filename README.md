# Ursus – tu było, tu będzie

Mapa inwestycji w dzielnicy Ursus prowadzona przez Bezpieczny i Zielony Ursus.
Przeniesiona z Google My Maps na GitHub Pages.

## Jak dodać albo zmienić obiekt

Edytuj plik [`nowe-obiekty.csv`](nowe-obiekty.csv) (na GitHubie: ikona ołówka → *Commit changes*).
Po zapisaniu automat w ciągu ok. minuty pobierze granice działek z usługi ULDK (GUGiK),
narysuje obiekt i wpisze do tabeli nadane ID.

| kolumna | co wpisać |
|---|---|
| `id` | puste = nowy obiekt; `UR-0123` = zmiana istniejącego (puste komórki niczego nie kasują) |
| `nazwa` | np. *Osiedle przy Regulskiej* |
| `warstwa` | identyfikator warstwy, lista niżej |
| `status` | identyfikator statusu, lista niżej |
| `dzialki` | obręb i numery, np. `2-11-06 15, 16, 17/2; 2-11-07 3` (sam numer = ten sam obręb co poprzedni) |
| `inwestor`, `opis`, `tu_bylo` | tekst |
| `linki` | adresy oddzielone spacją |
| `data`, `podsumowanie` | data zmiany i link do podsumowania miesiąca — trafiają do historii obiektu |
| `przetworzono`, `blad` | wypełnia automat; żeby przetworzyć wiersz jeszcze raz, wyczyść `przetworzono` |

**Warstwy:** `osiedla-istniejace`, `osiedla-budowane`, `osiedla-planowane`, `osiedla-zablokowane`,
`jednorodzinne`, `edukacja`, `kultura`, `sport`, `zdrowie`, `urzedy`, `religia`, `parki`, `skwery-place`,
`handel-uslugi`, `biura-przemysl`, `drogi`, `kolej-metro`, `rowery`, `parkingi`, `historia`, `pozostale`.
Nowe warstwy dopisuje się w [`data/warstwy.json`](data/warstwy.json).

**Statusy:** `istniejace`, `w_budowie`, `pnb`, `wniosek_pnb`, `wz`, `wniosek_wz`, `przygotowanie`,
`planowane`, `wstrzymane`, `odrzucone`, `anulowane`, `nieznany`.

Link do konkretnego obiektu: `…/#UR-0123`.

## Pliki

- `data/obiekty.geojson` — wszystkie obiekty (jedno źródło prawdy)
- `data/warstwy.json` — grupy, warstwy, kolory, statusy
- `dane-zrodlowe/mapa-google.kml` — eksport z Google My Maps (stan z dnia migracji)
- `dane-zrodlowe/do-sprawdzenia.csv` — obiekty, którym przy migracji zgadnięto status lub warstwę
- `scripts/import_kml.py` — import z KML (jednorazowy)
- `scripts/dodaj_z_tabeli.py` — obsługa tabeli (uruchamia go GitHub Actions)

Działki: GUGiK — Krajowa Integracja Ewidencji Gruntów (WMS) i ULDK.
