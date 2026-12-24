# T30 — Reakcja na dotyk i okna wysuwane od dołu

**Status:** approved (zakres wybrany przez Dawida 2026-12-24; specyfikacja i wdrożenie w jednym PR, akceptacja decyzji = merge)

## Cel

Przyciski reagują w chwili dotknięcia. Okna na telefonie wysuwają się od dołu i tam znikają, a ich tytuł jest na pasku obok „✕”.

## Kontekst

- Decyzje: `PLAN.md` → „Decyzje”, wiersze T30; okna z T20: `src/ui/common/Dialog.tsx`.
- Skill `apple-design`: `npx skills use "https://github.com/emilkowalski/skills" --skill "apple-design"` (sekcje 1, 3, 7, 14).
- Tryb pracy: Architekt tymczasowo realizuje zadania sam (`PLAN.md`, 2026-12-24).

## Kontrakty

- `Dialog` ma wymagany prop `title: string` i renderuje `<h2 id={labelledBy}>` na pasku. Zawartość okna nie powtarza tytułu.
- Zamknięcie: `dialog.close()` od razu (fokus wraca, strona działa), potem `data-closing` + `inert` do końca przejścia CSS. Bez przejść w przeglądarce element znika od razu.
- Ponowne otwarcie w trakcie zamykania odwraca ruch z bieżącej pozycji.
- Poniżej 640 px okno przylega do dołu; od 640 px jest wyśrodkowane i pojawia się przez przenikanie z lekkim powiększeniem.
- Style `:hover` działają tylko przy `(hover: hover)`, żeby po dotknięciu nie zostawało podświetlenie.

## Przypadki brzegowe

| Przypadek | Zachowanie |
| --------- | ---------- |
| `prefers-reduced-motion: reduce` | okna tylko przenikają, przyciski zmieniają kolor bez skalowania |
| Escape | ta sama animacja wyjścia co „✕” |
| Anulowanie wyboru pliku w „Ustawieniach” (`cancel` z `<input type="file">`) | okno zostaje otwarte |
| Zamknięcie, gdy lista przedmiotów jest w oknie | wysokość okna bez zmian w trakcie ruchu |
| Start sesji z okna | przejście do widoku przedmiotu od razu, bez animacji wyjścia |

## Pliki

Utwórz: `docs/tasks/T30-touch-dialogs.md`.

Zmień: `PLAN.md`, `docs/tasks/T29-subject-notes.md` (status), `src/ui/common/Dialog.tsx`, `src/ui/common/Dialog.test.tsx`, `src/ui/styles.css`, `src/ui/App.tsx`, `src/ui/goals/WeeklyGoalsPage.tsx`, `src/ui/home/NotesDialog.tsx`, `src/ui/home/QuickTopicDialog.tsx`, `src/ui/home/StartSessionCard.tsx`, `src/ui/sessions/AddSessionPanel.tsx`, `src/ui/sessions/SessionsPage.tsx`, `src/ui/stats/StatsPanel.tsx`, `src/ui/summary/SummaryPage.tsx`.

## Ograniczenia

- Domena, `src/app/`, storage, model danych i zależności bez zmian.
- Istniejące przypadki testowe bez zmian (wyjątek: `TestDialogHost` podaje `title` zamiast własnego `h2`); nowe mają prefiks `T30-`.

## Kryteria akceptacji

- [x] `npm run typecheck`, `npm run lint`, `npm run format:check`, `npm run check:boundaries`, `npm run build` kończą się kodem 0.
- [x] `npm test` zielone w strefie systemowej, `America/Los_Angeles` i `Pacific/Kiritimati`.
- [x] Przeglądarka (Chromium), iPhone 14, 360×740 i 1280×800: wszystkie osiem okien otwiera się i zamyka z animacją, bez poziomego przewijania.
- [ ] iPhone Dawida: płynność okien oraz pole tekstowe w „Dodaj notatkę” widoczne nad klawiaturą.

| ID | Plik testu | Przypadek | Oczekiwany wynik |
| -- | ---------- | --------- | ---------------- |
| T30-D1 | `src/ui/common/Dialog.test.tsx` | otwarte okno | tytuł jako `h2` nazywający okno |
| T30-D2 | `src/ui/common/Dialog.test.tsx` | zamknięcie | `open` od razu `false`, fokus na przycisku; `data-closing` i `inert` do końca animacji |
| T30-D3 | `src/ui/common/Dialog.test.tsx` | ponowne otwarcie w trakcie zamykania | okno otwarte; stara animacja niczego nie zmienia |
| T30-D4 | `src/ui/common/Dialog.test.tsx` | `cancel` z okna i z pola w środku | zamyka raz tylko ten z okna |

## Review Focus

- `data-closing` ustawiane przed `close()`: zwrot fokusu przelicza style i inaczej gubi punkt startu przejścia.
- Zdarzenie `close` przychodzi z opóźnieniem i nie może zamknąć okna otwartego ponownie.
