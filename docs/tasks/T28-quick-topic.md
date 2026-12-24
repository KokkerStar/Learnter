# T28 — Szybka notatka do powtórki z ekranu głównego

**Status:** done (PR #81)

## Cel

Z karty „Sesja” na ekranie głównym można dodać notatkę do powtórki dla wybranego przedmiotu bez rozpoczynania sesji i bez otwierania widoku przedmiotu. Notatka trafia do „Do powtórki” tego przedmiotu (ten sam `ReviewTopic` co w T13).

## Kontekst

- Decyzje: `PLAN.md` → „Decyzje”, wiersz T28 (wybór Dawida na karcie decyzji 2026-12-19: „Szybkie dodanie z ekranu głównego”).
- Zagadnienia: `topics.add(subjectId, text)` w `src/app/topics.ts` (`AddTopicResult`: `textEmpty`, `textTooLong`, `subjectUnavailable`), `TOPIC_TEXT_MAX` w `src/domain/topics.ts`; obecne dodawanie i komunikaty: `src/ui/topics/OpenTopics.tsx`.
- Karta „Sesja” i okno „Start sesji” (radia przedmiotów, domyślny przedmiot z ostatniej sesji): `src/ui/home/StartSessionCard.tsx` (T24/T25). Okna: `src/ui/common/Dialog.tsx`.
- Skille: `vercel-react-best-practices`, `frontend-design`.

## Kontrakty

### `src/ui/home/QuickTopicDialog.tsx` (nowy)

```ts
type QuickTopicDialogProps = {
  open: boolean;
  subjects: Subject[];               // tylko aktywne, kolejność jak w karcie
  defaultSubjectId: string | null;
  onClose: () => void;
  onSaved: (subject: Subject) => void;
};
export function QuickTopicDialog(props: QuickTopicDialogProps): React.JSX.Element;
```

- `Dialog` z nagłówkiem `h2` „Nowa notatka”, `initialFocus="textarea"`.
- `<fieldset>` z `<legend>` „Przedmiot”, radia jak w oknie „Start sesji” (te same klasy CSS wierszy); zaznaczony `defaultSubjectId` przy każdym otwarciu.
- `<label>` „Treść” + `<textarea>` (`maxLength={TOPIC_TEXT_MAX}`, 3 wiersze); pod nim tekst pomocniczy „Trafi do „Do powtórki” w widoku przedmiotu.”
- Przyciski: „Zapisz” (`btn-primary`, `type="submit"` formularza) i „Anuluj”. Zapis: `topics.add(subjectId, text)`; w trakcie przyciski i pola zablokowane.
  - sukces → wyczyszczenie treści, `onSaved(subject)`, zamknięcie okna;
  - `textEmpty` → błąd pola „Wpisz treść notatki.”; `textTooLong` → „Notatka może mieć najwyżej 200 znaków.”; `subjectUnavailable` albo wyjątek → alert w oknie „Nie udało się zapisać notatki.”; okno zostaje otwarte, treść zachowana.
- „Anuluj” / zamknięcie bez zapisu: treść zachowana do następnego otwarcia (jak szkic w T20).

### `src/ui/home/StartSessionCard.tsx`

- Pod głównym elementem karty (przycisk „Start sesji” albo wiersz trwającej sesji) przycisk „Dodaj notatkę” (`btn-secondary`, `aria-haspopup="dialog"`, min. 44 px), widoczny gdy są aktywne przedmioty (także w trakcie sesji); w stanie pustym (brak przedmiotów) niewidoczny.
- Domyślny przedmiot okna: trwa sesja → jej przedmiot (gdy aktywny); inaczej ten sam wybór co w „Start sesji” (przedmiot ostatniej sesji, gdy aktywny; inaczej pierwszy aktywny). Jedna funkcja pomocnicza w pliku dla obu okien.
- Po `onSaved`: w karcie komunikat `role="status"` „Zapisano notatkę: {nazwa przedmiotu}.”, znika przy następnym otwarciu któregokolwiek okna.

### CSS — `src/ui/styles.css`

- Przycisk „Dodaj notatkę” pod głównym elementem karty, pełna szerokość < 560 px; `textarea` jak pola formularzy (`form-input`); bez nowych literałów kolorów.

## Przypadki brzegowe

| Przypadek | Zachowanie |
| --------- | ---------- |
| Brak przedmiotów | brak przycisku „Dodaj notatkę” (karta jak w T24) |
| Trwa sesja | przycisk widoczny, domyślnie przedmiot sesji |
| Sesja trwa dla przedmiotu zarchiwizowanego | domyślnie przedmiot ostatniej sesji / pierwszy aktywny (zarchiwizowanego nie ma na liście) |
| Pusta albo z samych spacji treść | błąd pola, brak zapisu |
| Przedmiot zarchiwizowany w innej karcie między otwarciem a zapisem | `subjectUnavailable` → alert, okno otwarte |
| 12+ przedmiotów | lista przewija się w pionie (jak „Start sesji”), przyciski przyklejone do dołu okna (wzorzec T25) |

## Pliki

Utwórz: `src/ui/home/QuickTopicDialog.tsx`, `src/ui/home/QuickTopicDialog.test.tsx`.

Zmień: `src/ui/home/StartSessionCard.tsx`, `src/ui/styles.css`.

## Ograniczenia

- Bez nowych zależności i bez zmian w `src/domain/`, `src/app/`, storage, modelu, `Backup`. `OpenTopics` i widok przedmiotu bez zmian.
- Istniejące testy bez zmian (w tym `App.home.test.tsx`: zapytania o przycisk „Start sesji” po nazwie pozostają jednoznaczne).
- Testy: render `App` jak w `App.home.test.tsx` (`clock = Date.UTC(2026, 5, 14, 12, 0)`, `timeZone: () => 'Europe/Warsaw'`, `createMemoryRepositories()`, `newId` z licznika, reset `window.location.hash`). Test ID: prefiks `T28-`.

## Kryteria akceptacji

- [ ] CI zielone na PR (w tym `check:scope` dla gałęzi `t28-quick-topic`).
- [ ] Wszystkie istniejące testy zielone bez zmian.
- [ ] Każdy przypadek z tabeli niżej ma własny test, nazwa testu zawiera jego ID.
- [ ] Ręcznie (`npm run build` ; `npm run preview`, 360×740 i 1280×800, jasny i ciemny motyw, 12 przedmiotów): okno bez poziomego przewijania, przyciski widoczne bez przewijania listy; notatka widoczna potem w „Do powtórki” przedmiotu. Zrzuty w raporcie.
- [ ] PR z raportem i pakietem przekazania (`docs/process/handoff.md`).

| ID | Plik testu | Przypadek | Oczekiwany wynik |
| -- | ---------- | --------- | ---------------- |
| T28-Q1 | `QuickTopicDialog.test.tsx` | 2 przedmioty, ostatnia sesja „Fizyka”; klik „Dodaj notatkę” | okno „Nowa notatka”, radio „Fizyka” zaznaczone, fokus w polu „Treść” |
| T28-Q2 | `QuickTopicDialog.test.tsx` | wybór „Matematyka”, treść „Całki”, „Zapisz” | okno zamknięte; `repos.topics` ma zagadnienie „Całki” z `subjectId` Matematyki; status „Zapisano notatkę: Matematyka.”; brak trwającej sesji; hash bez zmian |
| T28-Q3 | `QuickTopicDialog.test.tsx` | treść „   ”, „Zapisz” | błąd „Wpisz treść notatki.”, okno otwarte, brak zagadnień w repo |
| T28-Q4 | `QuickTopicDialog.test.tsx` | `topics.add` zwraca `subjectUnavailable` (mock) | alert „Nie udało się zapisać notatki.”, okno otwarte, treść zachowana |
| T28-Q5 | `QuickTopicDialog.test.tsx` | trwa sesja „Matematyka”, ostatnio zakończona „Fizyka”; „Dodaj notatkę” | radio „Matematyka” zaznaczone |
| T28-Q6 | `QuickTopicDialog.test.tsx` | brak przedmiotów | brak przycisku „Dodaj notatkę” |
| T28-Q7 | `QuickTopicDialog.test.tsx` | treść „Szkic”, „Anuluj”, ponowne otwarcie | pole „Treść” zawiera „Szkic” |

## Review Focus

- Zapis nie startuje sesji i nie zmienia trasy; notatka pojawia się w `OpenTopics` przedmiotu (zdarzenia `topics`).
- Wspólny wybór domyślnego przedmiotu dla obu okien, bez duplikacji logiki.
- 360 px: karta „Sesja” nadal niska (dwa przyciski), okno bez poziomego przewijania.
