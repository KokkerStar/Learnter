# T29 — Podgląd notatek przedmiotu bez sesji

**Status:** approved (zlecone przez Dawida 2026-12-24; specyfikacja i wdrożenie w jednym PR, akceptacja decyzji = merge)

## Cel

Notatki każdego przedmiotu, także zarchiwizowanego, można otworzyć, dopisać i odznaczyć w osobnym widoku bez timera i bez sesji. Widok rozdziela zagadnienia „Do powtórki” i „Opanowane”.

## Kontekst

- Decyzje: `PLAN.md` → „Decyzje”, wiersze T29.
- Zagadnienia z T12–T14: `src/domain/topics.ts`, `src/app/topics.ts`, `src/ui/topics/OpenTopics.tsx`. Do T28 opanowane zagadnienia nie były nigdzie widoczne poza historią sesji (decyzja T14, zastąpiona w tym zadaniu).
- Trasy i widok przedmiotu z T23: `src/ui/navigation.ts`, `src/ui/App.tsx`, `src/ui/subject/SubjectView.tsx`. Karta „Sesja”: `src/ui/home/StartSessionCard.tsx` (T24, T28).
- Tryb pracy: Budowniczy niedostępny, więc Architekt wyjątkowo realizuje zadanie sam (polecenie Dawida z 2026-12-24).
- Skille: `tdd` (domena, `src/app/`), `vercel-react-best-practices`, `frontend-design`.

## Kontrakty

### `src/domain/topics.ts`

```ts
export type DoneTopic = OpenTopic & { doneDate: DateKey };
export type TopicCounts = { open: number; done: number };
export function doneTopics(sessions: StudySession[], subjectId: string, timeZone: string, topics?: ReviewTopic[]): DoneTopic[];
export function topicCounts(sessions: StudySession[], topics?: ReviewTopic[]): Record<string, TopicCounts>;
```

- `doneTopics`: zakończone sesje z `note` i `noteDoneAt` oraz zagadnienia z `doneAt`, najnowsze odznaczenie pierwsze.
- `topicCounts`: klucz `subjectId`; te same reguły co `openTopics` i `doneTopics`; trwająca sesja się nie liczy; przedmiot bez notatek nie ma klucza.

### `src/app/topics.ts`

```ts
listDone(subjectId: string): Promise<DoneTopic[]>;
countBySubject(): Promise<Record<string, TopicCounts>>;
```

### `src/ui/navigation.ts`

`Route` zyskuje `{ view: 'notes'; subjectId: string }` = `#/przedmiot/<id>/notatki`.

### `src/ui/notes/SubjectNotesView.tsx` (nowy)

- Nagłówek: link „‹ Ekran główny”, `h2` „Notatki: {nazwa}” z fokusem po wejściu, link „Otwórz przedmiot” (tylko aktywny przedmiot). Bez `TimerPanel`; `ActiveSessionBar` zostaje widoczny, gdy trwa sesja.
- Sekcje `OpenTopics` (dodawanie, edycja, usuwanie, „Cofnij” jak w T13/T14) i `DoneTopics`.
- Przedmiot zarchiwizowany: informacja, że nowe notatki wymagają przywrócenia; brak formularza dodawania; odznaczanie działa.

### `src/ui/topics/DoneTopics.tsx` (nowy), `src/ui/topics/OpenTopics.tsx`

- `DoneTopics({ subjectId })`: region „Opanowane (N)”, zaznaczone pola wyboru; odznaczenie wraca zagadnienie do „Do powtórki”. Pierwsze 20 pozycji, reszta po „Pokaż wszystkie (N)”.
- `OpenTopics` dostaje `canAdd?: boolean` (domyślnie `true`). Komunikat „Opanowane: … Cofnij” znika, gdy zagadnienie wróciło na listę inną drogą.

### Wejścia

- Karta „Sesja”: przycisk „Notatki” → okno „Notatki przedmiotów” (`src/ui/home/NotesDialog.tsx`): aktywne przedmioty oraz zarchiwizowane z notatkami, każdy jako link z liczbą „Do powtórki: X · Opanowane: Y”.
- „Ustawienia” → „Przedmioty”: link „Notatki” przy każdym przedmiocie, także w archiwum; zamyka okno.
- Widok przedmiotu: link „Notatki” w nagłówku.

## Przypadki brzegowe

| Przypadek | Zachowanie |
| --------- | ---------- |
| Brak notatek | „Brak zagadnień do powtórki.” i „Nie masz jeszcze opanowanych zagadnień.”; formularz dostępny |
| Długa treść, długi ciąg bez spacji, wiele linii | zawijanie w obrębie wiersza, łamanie linii zachowane, brak poziomego przewijania przy 360 px |
| Ponad 20 opanowanych | 20 najnowszych + „Pokaż wszystkie (N)” |
| Przedmiot zarchiwizowany | podgląd i odznaczanie; bez dodawania |
| Archiwizacja lub przywrócenie przy otwartym widoku | formularz znika lub wraca bez przeładowania |
| Zmiana notatek gdzie indziej (historia sesji, Stop) | obie listy i liczniki odświeżają się przez `topics.subscribe` |
| Nieznany przedmiot w adresie | widok główny, hash `#/` |
| Trwa sesja | sesja i zegar bez zmian; jej notatka pojawia się po zakończeniu (jak T12) |

## Pliki

Utwórz: `docs/tasks/T29-subject-notes.md`, `src/ui/notes/SubjectNotesView.tsx`, `src/ui/notes/SubjectNotesView.test.tsx`, `src/ui/topics/DoneTopics.tsx`, `src/ui/home/NotesDialog.tsx`.

Zmień: `PLAN.md`, `docs/tasks/T28-quick-topic.md` (status), `src/domain/topics.ts`, `src/domain/topics.test.ts`, `src/app/topics.ts`, `src/app/topics.test.ts`, `src/ui/navigation.ts`, `src/ui/navigation.test.ts`, `src/ui/App.tsx`, `src/ui/home/StartSessionCard.tsx`, `src/ui/subject/SubjectView.tsx`, `src/ui/subjects/SubjectsPage.tsx`, `src/ui/topics/OpenTopics.tsx`, `src/ui/styles.css`.

## Ograniczenia

- Model danych, `DB_VERSION`, `Backup`, storage i zależności bez zmian.
- Istniejące przypadki testowe bez zmian; nowe mają prefiks `T29-`.

## Kryteria akceptacji

- [x] `npm run typecheck`, `npm run lint`, `npx prettier --check src`, `npm run check:boundaries`, `npm run build` kończą się kodem 0.
- [x] `npm test` zielone w strefie systemowej, `America/Los_Angeles` i `Pacific/Kiritimati`.
- [x] Każdy przypadek z tabeli niżej ma test z jego ID w nazwie.
- [x] Przeglądarka, 360×740 i 1280×800: `document.documentElement.scrollWidth <= document.documentElement.clientWidth` w widoku notatek i na ekranie głównym; okna bez poziomego przewijania.

| ID | Plik testu | Przypadek | Oczekiwany wynik |
| -- | ---------- | --------- | ---------------- |
| T29-D1 | `src/domain/topics.test.ts` | opanowane sesje i zagadnienia, inne przedmioty, trwająca sesja | tylko opanowane tego przedmiotu, od najnowszego odznaczenia |
| T29-D2 | `src/domain/topics.test.ts` | `doneDate` w dwóch strefach | dzień lokalny danej strefy |
| T29-D3 | `src/domain/topics.test.ts` | liczniki wielu przedmiotów | zgodne z listami; brak klucza bez notatek |
| T29-A1 | `src/app/topics.test.ts` | odznaczenie i cofnięcie | `listDone` i `countBySubject` podążają za zmianą |
| T29-N1 | `src/ui/navigation.test.ts` | trasa notatek w obie strony, błędne adresy | `notes` albo `home` |
| T29-V1 | `src/ui/notes/SubjectNotesView.test.tsx` | „Notatki” → przedmiot | widok z fokusem na nagłówku; brak regionu „Sesja”; brak trwającej sesji |
| T29-V2 | `src/ui/notes/SubjectNotesView.test.tsx` | dodanie i odznaczenie | pozycja przechodzi do „Opanowane” |
| T29-V3 | `src/ui/notes/SubjectNotesView.test.tsx` | przywrócenie z „Opanowane” | wraca do „Do powtórki”; brak nieaktualnego „Cofnij” |
| T29-V4 | `src/ui/notes/SubjectNotesView.test.tsx` | pusty przedmiot | oba teksty pustego stanu i formularz |
| T29-V5 | `src/ui/notes/SubjectNotesView.test.tsx` | archiwum: okno i widok | przedmiot z notatkami na liście, bez notatek pominięty; brak formularza; odznaczanie działa |
| T29-V6 | `src/ui/notes/SubjectNotesView.test.tsx` | zmiana przez serwis, potem archiwizacja | listy i formularz aktualne bez przeładowania |
| T29-V7 | `src/ui/notes/SubjectNotesView.test.tsx` | 21 opanowanych | 20 pozycji, po „Pokaż wszystkie (21)” 21 |
| T29-V8 | `src/ui/notes/SubjectNotesView.test.tsx` | trwa sesja; dodanie i odznaczenie notatki | rekord sesji bez zmian, pasek sesji widoczny |
| T29-V9 | `src/ui/notes/SubjectNotesView.test.tsx` | link w „Ustawieniach” | okno zamknięte, widok notatek |
| T29-V10 | `src/ui/notes/SubjectNotesView.test.tsx` | nieznany przedmiot | widok główny, `#/` |

## Review Focus

- Żadna ścieżka widoku notatek nie woła `timer.*`.
- `listOpen`, `listDone` i liczniki stosują te same reguły, więc pozycja nie znika z obu list.
