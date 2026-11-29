# Kontrola eksportu PDF

## Materiał

| Element | Wartość |
|---|---|
| Wersja | tag `v1.0.0` |
| Źródło | `slides.pptx` (7 slajdów, 16:9) |
| Eksport | `slides.pdf`, PowerPoint dla Microsoft 365, PDF 1.7 |
| Data eksportu | 2026-11-29 21:37 |
| Liczba stron | 7 |
| Rozmiar strony | 960 × 540 pt = 13,333 × 7,5 cala |
| Źródło treści | `docs/slides.md` |
| Generator | `scripts/build_slides.py` |
| Sprawdzający | B (Kacper Stopa) |

## Lista kontrolna

| Kontrola | Wynik | Dowód |
|---|---|---|
| Wszystkie slajdy są w PDF | PASS — 7/7 | `pages 7` z PyMuPDF; strony 1–7 obejrzane poza edytorem |
| Proporcje 16:9 bez przycięć | PASS | 960 × 540 pt; brak czarnych pasów i uciętych krawędzi |
| Liczby i jednostki | PASS | patrz tabela stron; PLN, %, s, n |
| Etykiety wykresów | PASS | osie, wartości i podpisy paneli czytelne; trzeci panel HGB nie jest ucięty |
| Diagram architektury | PASS | pięć bloków i strzałki czytelne; brak nachodzenia tekstu |
| Zrzut formularza | PASS | wynik 70 113 zł, przedział 53 303–86 923 zł, wersje modelu i danych |
| Brak prywatnych danych | PASS | brak `C:\`, `E:\`, `Users`, nazwy użytkownika, e-maila i telefonu |
| Brak notatek prezentera w PDF | PASS | 7 slajdów ma notatki w PPTX, żadna nie występuje w tekście PDF |
| Fonty i polskie znaki | PASS | osadzone podzbiory Segoe UI i Consolas; brak brakujących glifów |
| Czytelność przy pokazie | PASS | kluczowe liczby 19–28 pkt, treść 8,4–13,5 pkt, przypisy 7,4–7,8 pkt |
| Źródło slajdów w repo | PASS | `slides.pptx`, `docs/slides.md`, `scripts/build_slides.py`, `docs/slides-assets/` |

## Przegląd każdej strony

| Strona | Co sprawdzono | Wynik |
|---:|---|---|
| 1 | R1–R3, `T-10: mediana 1,501 s`, cena 64 000 PLN, skład zespołu | PASS — liczby i etykiety czytelne, brak nachodzenia |
| 2 | 203 698; 233 040 × 103; 228 318 × 81; 142 588 / 30 555 / 30 555; 25; ograniczenie migawki | PASS — wykres podziału i tabela zgodne |
| 3 | MAE 14 049 vs 31 392; MAPE 24,5% vs próg 15%; 0,802; RF/HGB 12,8–12,9 tys. i 21,7–22,1% | PASS — tytuł nie sugeruje, że Ridge ma najniższe MAE |
| 4 | React → API/Pydantic → Runtime → Ridge + kalibrator → porównanie; 400/422/503/500; ADR-001 | PASS — diagram czytelny, brak ukrytego fallbacku |
| 5 | 70 112,82; 53 302,70–86 922,94; 70 113; 64 000; 89 passed; 1,501 s; 0,802; kod 1 | PASS — zrzut i liczby spójne, wyjaśnione zaokrąglenie |
| 6 | rok 39–62%; MAPE 24,3–24,5%; MAE ok. 14 tys.; trzy panele rankingu; ograniczenia | PASS — panele i etykiety czytelne, tytuł HGB nieucięty |
| 7 | role A/B/C, zakresy, dowody, tag `v1.0.0`, repo | PASS — brak prywatnych danych; nazwy i tag zgodne |

## Prywatność i notatki

- Tekst PDF nie zawiera ścieżek lokalnych, nazwy użytkownika ani adresów e-mail.
- Zrzut formularza zawiera wyłącznie dane demo (Toyota Corolla, 65 000 km, 64 000 PLN); nie ma danych osobowych.
- Notatki prezentera są w `slides.pptx`, ale eksport PDF ich nie zawiera. Sprawdzono unikalne fragmenty notatek każdego slajdu: wszystkie `False` w tekście PDF.
- Metadane PDF nie zawierają autora ani tematu; to poprawne dla publicznej wersji.

## Czytelność

- Najmniejszy tekst to przypisy źródłowe 7,4–7,8 pkt; nie zawierają liczb decyzyjnych.
- Kluczowe wartości (prognoza, MAE, MAPE, liczebność) mają 19–28 pkt.
- Wykresy i diagramy są wektorowe lub w wystarczającej rozdzielczości; sprawdzone przy 150 dpi i w podglądzie 100%.
- Slajd 7 ma dużo pustego pola w kartach, ale nie wpływa to na czytelność ani kompletność treści.

## Wniosek

**PASS.** `slides.pdf` ma wszystkie 7 slajdów, czytelne liczby i etykiety, brak prywatnych danych i brak notatek prezentera. Plik jest gotowy do pokazu i do załączenia w wydaniu. Źródło slajdów pozostaje w repozytorium jako `slides.pptx` i `docs/slides.md`.
