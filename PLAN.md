# PLAN.md — Study Tracker, MVP (Etap 1)

Jedno źródło prawdy dla zakresu, modelu danych, stacku i decyzji. Status każdej sekcji: **[zatwierdzone]** albo **[propozycja]** (czeka na akceptację Dawida).

## Zakres MVP [zatwierdzone]

1. Przedmioty: dodawanie, lista, edycja nazwy/koloru/celu godzinowego, archiwizacja.
2. Timer sesji dla przedmiotu: start / pauza / wznów / stop; ręczne dodanie i korekta sesji.
3. Heatmapa dziennej aktywności (minuty/dzień, skala intensywności).
4. Podsumowania: dziś / 7 dni / 30 dni / łącznie, podział na przedmioty.
5. Trwały zapis danych.
6. Responsywny UI: telefon i desktop.

Pierwszy krok po MVP: PWA (instalowalność, offline). Później (architektura ma je umożliwić bez przebudowy): cele i powiadomienia, statystyki zaawansowane, konto i synchronizacja, eksport danych.

## Stack [zatwierdzone]

- Web SPA: **React + TypeScript (strict) + Vite**, responsywna. Wersje przypięte (T01): Vite 7.x z `rollup` nadpisanym na `@rollup/wasm-node` (Windows Application Control blokuje natywne moduły `.node`), TypeScript 6.0.x (zakres wspierany przez `typescript-eslint`). Podbicie do Vite 8 / TS 7 — osobne zadanie, gdy blokada i wsparcie na to pozwolą.
- Node.js **26 LTS** (`.nvmrc`), instalowany przez `fnm`.
- Storage: **lokalnie w IndexedDB** (biblioteka `idb`; testy z `fake-indexeddb`), za interfejsami repozytoriów; backend/sync w późniejszym etapie jako kolejna implementacja tych samych interfejsów.
- Testy: **Vitest** (domena + repozytoria), React Testing Library (komponenty) w środowisku `jsdom` włączanym per plik komentarzem `// @vitest-environment jsdom`.
- Lint/format: ESLint + Prettier.
- Daty: `date-fns` + `@date-fns/tz` (strefy czasowe, DST).

## Architektura [zatwierdzone]

```
src/
  domain/        # typy, reguły, agregacje — czyste funkcje, zero zależności od UI/storage
  storage/       # interfejsy repozytoriów + implementacje (IndexedDB, in-memory do testów)
  app/           # use-case'y łączące domenę i storage (np. startSession, archiveSubject)
  ui/            # komponenty React, korzystają tylko z app/ i typów domain/
```

Kierunek zależności: `ui → app → domain`, `app → storage (interfejsy)`. `domain` nie importuje niczego z pozostałych warstw.

## Model danych [zatwierdzone]

```ts
type Subject = {
  id: string;            // UUID
  name: string;          // niepusty, unikalny wśród aktywnych
  color: string;         // hex #RRGGBB
  weeklyGoalMinutes?: number;
  archivedAt?: number;   // epoch ms; obecne = zarchiwizowany
  createdAt: number;
};

type StudySession = {
  id: string;
  subjectId: string;
  startedAt: number;     // epoch ms (UTC)
  endedAt?: number;      // brak = sesja trwa
  pausedMs: number;      // suma pauz
  pausedAt?: number;     // obecne = aktualnie w pauzie
  source: 'timer' | 'manual';
  note?: string;
  noteDoneAt?: number;   // T12: zagadnienie z `note` opanowane; tylko z `note`
};

type DateKey = string;   // 'YYYY-MM-DD' w strefie użytkownika

type ReviewTopic = {     // T13: zagadnienie do powtórki dodane przy przedmiocie, bez sesji
  id: string;
  subjectId: string;
  text: string;          // przycięty, 1–200 znaków
  createdAt: number;     // epoch ms
  doneAt?: number;       // obecne = opanowane
};

type Backup = {          // plik eksportu/importu (T11), nie zapisywany w bazie
  format: 'lllearnter-backup';
  version: 1 | 2;        // eksport v2 (T13); import v1 → topics []
  exportedAt: number;    // epoch ms
  subjects: Subject[];   // także zarchiwizowane
  sessions: StudySession[]; // także aktywna
  topics: ReviewTopic[]; // v2
};

type DailySummary = {    // wyliczane, nie zapisywane
  date: DateKey;
  totalMs: number;
  bySubjectMs: Record<string, number>; // subjectId → ms
};
```

- Czas efektywny sesji = `(endedAt ?? pausedAt ?? now) − startedAt − pausedMs`, nie mniej niż 0.
- Przechowujemy instanty UTC; dzień liczymy przy agregacji w strefie użytkownika (IANA, np. `Europe/Warsaw`).
- Agregacje liczą w ms; zaokrąglenie do minut tylko przy wyświetlaniu (UI). Dzięki temu suma `bySubjectMs` = `totalMs`.

## Przypadki brzegowe [zatwierdzone]

- **Pusty stan** — każdy widok ma zdefiniowany ekran bez danych; agregacje zwracają zera, nie `undefined`.
- **Dzień z 0 minut** — heatmapa i podsumowania zawierają każdy dzień zakresu, także z `totalMinutes: 0`.
- **Granica dnia / strefa czasowa** — sesja przechodząca przez północ dzielona proporcjonalnie na dni lokalne; dni liczone przez `Intl` w bieżącej strefie (obsługa DST: doba 23/25 h).
- **Usunięcie przedmiotu z sesjami** — w MVP tylko archiwizacja: przedmiot znika z wyboru do nowych sesji, jego sesje zostają w statystykach; przywrócenie z archiwum możliwe.
- **Bardzo długa sesja** — jedna aktywna sesja naraz; sesja > 12 h przy stopie wymaga potwierdzenia/korekty czasu końca; timer odtwarza stan po przeładowaniu strony z `startedAt`/`pausedAt`.
- **Ręczna sesja** — `endedAt > startedAt`, brak nakładania się z innymi sesjami tego samego przedmiotu.

## Etapy i zadania [zatwierdzone]

| ID  | Zadanie | Zależy od |
| --- | ------- | --------- |
| T01 | Środowisko Node + szkielet projektu (Vite + React + TS + Vitest + ESLint) | — |
| T02 | Domena: typy + agregacje (dzień lokalny, `DailySummary`, podsumowania okresów, heatmapa, streak) z testami przypadków brzegowych | T01 |
| T03 | Storage: interfejsy repozytoriów + implementacja in-memory + IndexedDB | T02 |
| T04 | Use-case'y przedmiotów + UI CRUD przedmiotów | T03 |
| T05 | Timer sesji (start/pauza/wznów/stop, odtwarzanie po reload, potwierdzenie > 12 h) | T04 |
| T05b | Historia sesji: ręczne dodanie, korekta, usunięcie | T05 |
| T05c | Edycja sesji zachowuje sekundy (poprawka z review T05b) | T05b |
| T06 | Widok heatmapy | T02, T05, T05c |
| T07 | Widok podsumowań | T02, T05 |
| T08 | PWA: manifest + service worker (pierwszy krok po MVP) | T07 |
| T09 | Hosting HTTPS (np. GitHub Pages) — instalacja na telefonie | T08 |
| T10 | Postęp celu tygodniowego (pierwsze zadanie etapu „cele”) | T07 |
| T11 | Eksport i import danych (plik JSON): kopia zapasowa i przeniesienie między urządzeniami | T10 |
| T12 | Zagadnienia do powtórki z notatek sesji | T11 |
| T13 | Własne zagadnienia do powtórki przy przedmiocie | T12 |
| T14 | Edycja i usuwanie własnych zagadnień | T13 |
| T15 | Szczegóły wybranego dnia na heatmapie | T14 |
| T16 | Historia celów tygodniowych | T15 |
| T17 | Scalanie kopii z drugiego urządzenia (import bez zastępowania) | T16 |
| T18 | Poprawki z review T12–T17 (ostrzeżenie importu, błąd karty dnia, „Usuń” w trakcie edycji, autozapis notatki) | T17 |
| T19 | Zmiana nazwy aplikacji na „Learnter” (UI, manifest PWA, plik kopii, komunikaty) | T18 |
| T20 | Przyciski „Dodaj” i „Historia”: ręczna sesja i historia sesji w oknach zamiast stałych sekcji | T18 |
| T21 | Heatmapa jako karta główna, pasek „Start” z pigułkami przedmiotów, „Przedmioty” i „Dane” w oknie „Ustawienia” | T19, T20 |
| T22 | Motyw ciemny i jasny oraz wybór koloru akcentu | T21 |
| T23 | Lista przedmiotów na ekranie głównym i widok przedmiotu (timer, zagadnienia, czas przedmiotu) | T21 |
| T24 | „Start sesji” z wyborem przedmiotu w oknie zamiast listy na ekranie głównym; wykres słupkowy celów tygodniowych z linią 100% i historią w oknie | T23 |
| T25 | Słupki celów w kolorze przedmiotu, pełna nazwa słupka w `title`, przyklejone przyciski okna „Start sesji”, test paska trwającej sesji | T24 |
| T26 | Okno „Statystyki” z karty „Podsumowanie”: 12 tygodni ze średnią, dni tygodnia, pora dnia (30 dni) | T25 |
| T27 | Adres strony po zmianie nazwy repo na `Learnter` (baza buildu Pages z nazwy repo) | T26 |
| T28 | Szybka notatka do powtórki z karty „Sesja” (okno z wyborem przedmiotu, bez sesji) | T27 |
| T29 | Podgląd notatek przedmiotu bez sesji: osobny widok „Do powtórki” i „Opanowane”, także dla archiwum | T28 |
| T30 | Reakcja przycisków na dotyk; okna wysuwane od dołu na telefonie, z tytułem na pasku | T20, T29 |

Specyfikacje: `docs/tasks/`. Kolejne zadanie Architekt pisze po merge poprzedniego.

## Skille kandydaci

Wynik `find-skills` (skills.sh, 2026-12-09). Włączone skille: `AGENTS.md` → „Skille”. Poniższe dodajemy, gdy pojawi się potrzeba, po akceptacji Dawida.

| Skill | Instalacje | Kiedy warto |
| ----- | ---------- | ----------- |
| `obra/superpowers@verification-before-completion` | 308K | gdy raporty Budowniczego deklarują ✅ bez dowodu |
| `obra/superpowers@systematic-debugging` | 368K | przy pierwszym trudnym błędzie |
| `anthropics/skills@webapp-testing` | 228K | od T04: testy UI w przeglądarce (Playwright) |
| `wshobson/agents@typescript-advanced-types` | — | gdy typy domeny urosną (unie dyskryminowane) |

IndexedDB / stan: brak skilla o wystarczającej reputacji (wyniki < 1K instalacji lub nieznane źródła). Wzorzec repozytorium definiuje T03.

## Decyzje

| Data | Decyzja | Status |
| ---- | ------- | ------ |
| 2026-12-09 | Role Architekt/Budowniczy/Dawid i formaty pracy wg `AGENTS.md` | zatwierdzone |
| 2026-12-09 | Skille `writing-for-agents` i `find-skills` w `.claude/skills/` | zatwierdzone |
| 2026-12-09 | Stack: React + TS + Vite + Vitest; storage lokalny IndexedDB za repozytoriami | zatwierdzone |
| 2026-12-09 | Najpierw responsywna aplikacja web; PWA jako krok po MVP (T08) | zatwierdzone |
| 2026-12-09 | Przedmioty archiwizowane zamiast usuwania; sesja > 12 h wymaga potwierdzenia | zatwierdzone |
| 2026-12-09 | Skille `tdd`, `vercel-react-best-practices`, `frontend-design` w `.claude/skills/` | zatwierdzone |
| 2026-12-09 | Skill `writing-plans` dla Architekta; plan wdrożenia w `docs/tasks/TNN-<slug>.plan.md` obok specyfikacji | zatwierdzone |
| 2026-12-09 | Node 26 LTS przez `fnm`; Budowniczy na Windows + PowerShell 5.1; LF w repo | zatwierdzone |
| 2026-12-09 | `DailySummary` w ms (`totalMs`, `bySubjectMs`), minuty tylko w UI; daty przez `date-fns` + `@date-fns/tz`; funkcje domeny dostają `now` i `timeZone` w argumentach | zatwierdzone |
| 2026-12-09 | Storage: `idb` (cienka nakładka na IndexedDB) zamiast Dexie; testy kontraktowe wspólne dla in-memory i IndexedDB (`fake-indexeddb`) | zatwierdzone |
| 2026-12-09 | T01: Vite 7 + `@rollup/wasm-node` (Windows Application Control), TypeScript ~6.0 (`typescript-eslint`) | zatwierdzone |
| 2026-12-09 | Storage (uwagi z review T03): kolejność sesji o równym `startedAt` nieokreślona w kontrakcie; pierwsza migracja schematu dodaje `blocking` → `db.close()` w `openDB` | zatwierdzone |
| 2026-12-09 | T04: testy UI — `@testing-library/react` + `user-event` + `jsdom` (czysty JS, bez modułów `.node`); bez `jest-dom` i bez zmian `vite.config.ts` | zatwierdzone |
| 2026-12-09 | T04: walidacja przedmiotu w `domain/subject.ts`; use-case'y jako serwis `createSubjectService({ repos, now, newId })`; UI dostaje serwisy przez kontekst React, `main.tsx` jest jedynym miejscem składania storage | zatwierdzone |
| 2026-12-09 | T04: teksty UI po polsku, wpisane w komponentach (bez biblioteki i18n w MVP); nazwa przedmiotu unikalna wśród aktywnych bez względu na wielkość liter, kolor zapisywany małymi literami | zatwierdzone |
| 2026-12-09 | Podział T05 na T05 (timer) i T05b (ręczne sesje) | zatwierdzone |
| 2026-12-09 | T05: przejścia timera jako czyste funkcje w `domain/timer.ts`; reguły „jedna aktywna sesja” i „> 12 h wymaga potwierdzenia” egzekwuje serwis `app/timer.ts` (jawny `endedAt` = potwierdzenie) | zatwierdzone |
| 2026-12-09 | T05: `SubjectService.subscribe` + hook `useSubjectList` — widoki współdzielą listę przedmiotów bez biblioteki stanu; `AppServices.now` jako zegar UI | zatwierdzone |
| 2026-12-09 | T05: błąd zapisu w UI → wspólny komunikat `role="alert"`; komendy kontrolne `Select-String` pomijają `*.test.*` | zatwierdzone |
| 2026-12-09 | T05b: reguły poprawności sesji (zakres, przyszłość, nakładanie w obrębie przedmiotu, > 12 h) w `domain/sessionInput.ts`, wspólne dla dodania i korekty (także sesji z timera) | zatwierdzone |
| 2026-12-09 | T05b: sesje można usuwać (po potwierdzeniu w UI); przedmioty nadal tylko archiwizujemy | zatwierdzone |
| 2026-12-09 | T05b: wspólny `ChangeEmitter` sesji dla timera i historii; historia pokazuje 20 ostatnich zakończonych sesji | zatwierdzone |
| 2026-12-09 | T05c: pole czasu bez zmian w formularzu sesji zachowuje oryginalny czas (ms); `datetime-local` zostaje z dokładnością do minuty | zatwierdzone |
| 2026-12-09 | T06: heatmapa 53 tygodni (bieżący + 52), tydzień od poniedziałku, mapa jako `<table>` HTML/CSS bez biblioteki wykresów; na telefonie przewijany kontener ustawiony na bieżący tydzień | zatwierdzone |
| 2026-12-09 | T06: poziomy z `DEFAULT_LEVEL_THRESHOLDS_MIN` (1/30/60/120 min); kolory jednego odcienia (niebieski, jasny → ciemny); każda komórka ma tekst „data: czas”, legenda i liczby obok mapy | zatwierdzone |
| 2026-12-09 | T06: w tym samym widoku obecna i najdłuższa seria (z całej historii), aktywne dni i łączny czas (z zakresu mapy) | zatwierdzone |
| 2026-12-09 | T06: strefa użytkownika jako `AppDeps.timeZone?: () => string` (domyślnie strefa przeglądarki z `Intl`); typ widoku `HeatmapColumn` w `domain/calendar.ts` | zatwierdzone |
| 2026-12-09 | T06 (MVP): szczegóły dnia na telefonie tylko w liczbach nad mapą i w tekście komórek (bez akcji po dotknięciu); mapa nie odświeża się sama o północy, tylko przy zmianie sesji | zatwierdzone |
| 2026-12-09 | T07: podsumowania dziś / 7 / 30 dni (kroczące) / łącznie jako kafelki; podział na przedmioty dla wybranego okresu (domyślnie 7 dni) jako lista z paskami HTML/CSS w kolorze przedmiotu, czasem i udziałem % | zatwierdzone |
| 2026-12-09 | T07: kolejność i udziały w `domain/breakdown.ts`; strefa przez wspólne `app/timeZone.ts`; zarchiwizowane i nieznane przedmioty widoczne w podziale | zatwierdzone |
| 2026-12-09 | T07: postęp celu tygodniowego (`weeklyGoalMinutes`) poza T07 — osobne zadanie po MVP („cele”) | zatwierdzone |
| 2026-12-09 | T08: PWA przez `vite-plugin-pwa` 2.x (dev, `generateSW`, precache całego buildu, `autoUpdate`); SW tylko w buildzie; nazwa w manifeście „LLLearnter”; ikony (motyw siatki heatmapy) dostarcza Architekt w `public/icons/` | zatwierdzone |
| 2026-12-09 | T08: bez zapasowego generatora ID — SW i `crypto.randomUUID()` wymagają tego samego bezpiecznego kontekstu (HTTPS / `localhost`); używanie na telefonie wymaga hostingu HTTPS (osobna decyzja) | zatwierdzone |
| 2026-12-09 | T08 obejmuje instalację na komputerze (`localhost`); instalacja na telefonie przez HTTPS jako osobne zadanie T09 (hosting, np. GitHub Pages; sprawdzić ograniczenia prywatnego repo) | zatwierdzone |
| 2026-12-09 | T09: hosting na GitHub Pages (repo publiczne → plan Free wystarcza) przez GitHub Actions; deploy przy pushu do `main` po `typecheck`, `lint` i testach; baza `/LLLearnter/` tylko w buildzie na Pages | zatwierdzone |
| 2026-12-09 | T09: dane zostają lokalne na każdym urządzeniu (telefon i komputer osobno); synchronizacja/eksport jako osobne zadania po MVP | zatwierdzone |
| 2026-12-09 | T10: tydzień celu = tydzień kalendarzowy poniedziałek–niedziela w strefie użytkownika (jak kolumny heatmapy) | zatwierdzone |
| 2026-12-09 | T10: postęp liczony dla aktywnych przedmiotów z celem; zarchiwizowane bez pozycji celu (ich sesje nadal w sumach); procent bez górnego limitu, pasek do 100% | zatwierdzone |
| 2026-12-09 | T10: osobna sekcja „Cele tygodniowe” pod timerem, z własnym serwisem `goals` (bez zmian w `SummaryOverview` i typie `Period`); historia poprzednich tygodni i powiadomienia poza T10 | zatwierdzone |
| 2026-12-09 | Kolejne zadanie po T10: eksport/import danych do pliku JSON (T11); specyfikację Architekt pisze po merge T10 | zatwierdzone |
| 2026-12-09 | T11: import zastępuje wszystkie dane na urządzeniu po potwierdzeniu (wybór Dawida); scalanie danych dwóch urządzeń jako osobne zadanie później | zatwierdzone |
| 2026-12-09 | T11: plik `Backup` v1 (model wyżej), nazwa `lllearnter-RRRR-MM-DD.json` wg dnia lokalnego; walidacja całego pliku przed zapisem, wszystko albo nic | zatwierdzone |
| 2026-12-09 | T11: `Repositories.replaceAll` — atomowa wymiana danych w jednej transakcji IndexedDB (`abort` przy błędzie), bez zmiany `DB_VERSION`; po imporcie przeładowanie strony | zatwierdzone |
| 2026-12-09 | T11: eksport przez `Blob` + `<a download>`, import przez `<input type="file">`, bez bibliotek; zapis pliku na iOS w trybie standalone do sprawdzenia na telefonie (zapas: Web Share API w osobnym zadaniu) | zatwierdzone |
| 2026-12-10 | T12: notatka sesji = zagadnienie do powtórki; stan „opanowane” jako pole `StudySession.noteDoneAt` (bez nowej tabeli, bez zmiany `DB_VERSION`, `Backup` zostaje v1); usunięcie sesji usuwa jej zagadnienie | zatwierdzone |
| 2026-12-10 | T12: lista otwartych zagadnień w panelu timera dla wybranego / aktywnego przedmiotu; notatka wpisywana także w trakcie sesji z timera (`timer.setNote`); odznaczenie „Opanowane” w historii sesji | zatwierdzone |
| 2026-12-10 | T12: zmiana treści notatki przy edycji sesji otwiera zagadnienie ponownie; istniejące notatki sprzed T12 stają się otwartymi zagadnieniami | zatwierdzone |
| 2026-12-10 | T13: zagadnienie bez sesji jako osobny typ `ReviewTopic` w nowym magazynie IndexedDB `topics` (`DB_VERSION` 2, migracja zachowuje dane, `blocking` → `db.close()`); sesje i statystyki bez zmian | zatwierdzone |
| 2026-12-10 | T13: `Backup` v2 z `topics`; import v1 nadal działa (zagadnienia puste); eksport zawsze v2 | zatwierdzone |
| 2026-12-10 | T13: dodawanie i cofanie zaznaczenia w liście „Do powtórki” w panelu timera (jedna lista dla notatek sesji i zagadnień); bez edycji i usuwania zagadnień w T13 | zatwierdzone |
| 2026-12-10 | Skill `handoff` (mattpocock/skills) w `.claude/skills/` dla Architekta | zatwierdzone |
| 2026-12-10 | T14: edycja i usuwanie tylko własnych zagadnień (`ReviewTopic`) w liście „Do powtórki”; notatki sesji nadal zmienia się w historii sesji | zatwierdzone |
| 2026-12-10 | T14: usunięcie zagadnienia trwałe (`TopicRepository.delete`, bez zmiany `DB_VERSION` i `Backup`), bez okna potwierdzenia, z „Cofnij” przywracającym identyczny obiekt; jeden komunikat „Cofnij” dla „Opanowane” i „Usunięto” | zatwierdzone |
| 2026-12-10 | T14: opanowane zagadnienia pozostają ukryte (bez widoku archiwum zagadnień); ich edycja i usuwanie poza T14 | zatwierdzone |
| 2026-12-10 | T15: karta „Szczegóły dnia” pod heatmapą; dzień wybierany kliknięciem/stuknięciem komórki (przycisk w `<td>`), strzałkami (roving tabindex) i przyciskami „‹ ›”; domyślnie dziś; zastępuje decyzję T06 o braku akcji po dotknięciu | zatwierdzone |
| 2026-12-10 | T15: karta pokazuje łączny czas, podział na przedmioty (jak T07, bez pasków) i sesje dnia z godzinami w strefie użytkownika; sesja przez północ w obu dniach z częścią czasu danego dnia i dopiskiem daty; tylko podgląd (edycja sesji zostaje w historii) | zatwierdzone |
| 2026-12-10 | T15: wyliczenie w nowej czystej funkcji `domain/dayDetail.ts` (te same części co `splitByDay`/heatmapa) i `ActivityService.getDay`; odświeżanie po zdarzeniach sesji oraz co 60 s tylko gdy trwa sesja z timera (`ActivityOverview.running`) | zatwierdzone |
| 2026-12-10 | Identyfikatory testów: wszystkie litery zajęte, od T15 prefiks z numerem zadania (`T15-D1`) | zatwierdzone |
| 2026-12-10 | T16: historia 8 ostatnich zakończonych tygodni dla aktywnych przedmiotów z celem, w sekcji „Cele tygodniowe” (znaczniki osiągnięty/nieosiągnięty + „X z Y”); bez bieżącego tygodnia | zatwierdzone |
| 2026-12-10 | T16: historia porównuje z obecnym celem przedmiotu (cele nie są wersjonowane; bez zmiany modelu danych i `DB_VERSION`); UI mówi to wprost: „Historia według obecnego celu.” | zatwierdzone |
| 2026-12-10 | T16: tygodnie sprzed utworzenia przedmiotu pominięte (`createdAt < endsAt` tygodnia); sumy przez `GoalsService.getPastWeeks` (jeden odczyt sesji), ocena w czystej `goalHistory` w domenie | zatwierdzone |
| 2026-12-11 | Pakiet przekazania (`docs/process/handoff.md`): Budowniczy → Architekt w opisie PR (szablon `.github/pull_request_template.md`), Architekt → Budowniczy/Dawid jako komentarz review w PR z blokiem „Następny krok”; merge tylko Dawid, akceptacja tylko od Dawida, maks. 2 rundy poprawek | zatwierdzone |
| 2026-12-11 | CI na PR (`.github/workflows/ci.yml`): typecheck, lint, Prettier, granice warstw i LF (`scripts/check-boundaries.mjs`), zakres plików względem „Pliki” specyfikacji dla gałęzi `tNN-*` (`scripts/check-scope.mjs`), build, testy w trzech strefach | zatwierdzone |
| 2026-12-11 | T17: „Scal z danymi” obok „Zastąp dane” (T11); rekordy łączone po `id`, rekord lokalny zawsze wygrywa (brak pól daty zmiany w modelu); bez zmian modelu, `Backup` v2 i storage (zapis przez `replaceAll`) | zatwierdzone |
| 2026-12-11 | T17: aktywny przedmiot z pliku o nazwie aktywnego lokalnego (jak `isNameTaken`) łączony z lokalnym — jego sesje i zagadnienia dostają lokalny `subjectId` | zatwierdzone |
| 2026-12-11 | T17: pomijane są sesje z pliku nakładające się na sesje tego samego przedmiotu oraz sesje trwające; podgląd liczby dodanych / połączonych / pominiętych rekordów przed potwierdzeniem | zatwierdzone |
| 2026-12-11 | T18: cztery nieblokujące uwagi z review T12–T17 w jednym małym zadaniu bez planu (kroki A–D w specyfikacji); `timer.setNote` bez zapisu i zdarzenia przy niezmienionej notatce | zatwierdzone |
| 2026-12-11 | T19: nazwa „Learnter” w tytule strony, nagłówku, manifeście PWA (`name`, `short_name`), nazwie pliku kopii (`learnter-RRRR-MM-DD.json`) i komunikatach importu; bez zmian: `BACKUP_FORMAT` (`lllearnter-backup`, zgodność starych kopii), nazwa bazy IndexedDB, nazwa paczki, repozytorium, `base` i adres GitHub Pages (zmiana repo/adresu = osobna decyzja) | zatwierdzone (Dawid, 2026-12-16) |
| 2026-12-16 | T20: nagłówek z przyciskami „Dodaj” (okno dodawania ręcznej sesji) i „Historia” (okno historii sesji); sekcja historii i formularz znikają z głównego ekranu; funkcje T05b/T05c/T12 bez zmian | zatwierdzone |
| 2026-12-16 | T20: okna jako natywny `<dialog>` + `showModal()` we wspólnym `ui/common/Dialog.tsx` (Escape, „wstecz”, inert tła i zwrot fokusu natywnie; klik w tło skryptem; scroll lock przez `overscroll-behavior`); bez bibliotek UI | zatwierdzone |
| 2026-12-16 | T20: zamknięcie okna nie gubi stanu (treść stale zamontowana): szkic dodawania i edycja w historii zostają; „Anuluj” i udany zapis czyszczą formularz dodawania | zatwierdzone |
| 2026-12-16 | T20: przycisk „Dodaj” w nagłówku ma dostępną nazwę „Dodaj sesję” (`aria-label`), bo „Dodaj” przedmiotu i zagadnienia też są na ekranie; zgłoszone przez Budowniczego (kolizja z U1) | zatwierdzone (merge PR #57) |
| 2026-12-16 | T21: główny ekran od góry: karta „Aktywność” (seria, dziś, heatmapa), pasek „Start”, potem cele i podsumowanie; „Przedmioty” i „Dane” w oknie „Ustawienia” (ikona w nagłówku, `Dialog` z T20); motyw niebieski | zatwierdzone (Dawid, 2026-12-16) |
| 2026-12-16 | T21: wybór przedmiotu w timerze jako pigułki (natywne radia w `fieldset`) zamiast `<select>`; „Dziś” w karcie aktywności z komórki dzisiejszego dnia heatmapy (bez zmian w `src/app/` i domenie); od 1024 px szerokość 64rem i heatmapa bez przewijania | zatwierdzone (Dawid, 2026-12-16) |
| 2026-12-16 | T22 (po T21): motyw ciemny i jasny (domyślnie wg systemu, z wyborem ręcznym) i wybór koloru akcentu z małej puli sprawdzonej pod kątem kontrastu; ustawienie zapisane w przeglądarce poza danymi nauki (bez zmian modelu i `Backup`) | zatwierdzone (Dawid, 2026-12-19) |
| 2026-12-18 | T23: ekran główny z listą przedmiotów; widok przedmiotu (timer tylko dla niego, „Do powtórki”, jego czas) pod `#/przedmiot/<id>`; nawigacja przez hash bez biblioteki routera; pigułki z T21 usunięte | zatwierdzone |
| 2026-12-18 | T23: jedna trwająca sesja jak dotąd; widok innego przedmiotu pokazuje ją z linkiem zamiast „Start”; pasek trwającej sesji na pozostałych widokach (bez sterowania) | zatwierdzone |
| 2026-12-18 | T23: bez zmian modelu, bazy, kopii i `src/app/`; czas przedmiotu z istniejących `bySubjectMs` (podsumowanie, tydzień) | zatwierdzone |
| 2026-12-18 | T23: region listy na ekranie głównym nazywa się „Twoje przedmioty” (różny od „Przedmioty” w „Ustawieniach”); zgłoszone przez Budowniczego (kolizja w `SubjectsPage.test.tsx` U2–U4) | zatwierdzone (merge PR ze zmianą) |
| 2026-12-18 | T24: ekran główny bez listy przedmiotów; karta „Sesja” z przyciskiem „Start sesji” (okno z radiami, domyślnie przedmiot ostatniej sesji; „Start” albo „Otwórz przedmiot”) albo z trwającą sesją i „Wróć do sesji” | zatwierdzone |
| 2026-12-18 | T24: „Cele tygodniowe” jako jeden wykres słupkowy HTML/CSS (bez biblioteki) z przerywaną linią 100%, procentem nad słupkiem, słupkiem jako linkiem do widoku przedmiotu i zdaniem „Zrealizowano X z Y celów (Z%)”; skala w czystej `goalChart` w domenie; historia T16 w oknie „Historia celów” | zatwierdzone |
| 2026-12-19 | T25: słupek celu ma kolor swojego przedmiotu (zamiast akcentu i zieleni dla osiągniętych); cel osiągnięty oznacza tylko ✓ przy procencie; zmienna `--goal-met` usunięta | zatwierdzone (Dawid, 2026-12-19) |
| 2026-12-19 | T25: przyciski okna „Start sesji” przyklejone do dołu okna (`position: sticky`), widoczne bez przewijania listy przedmiotów | zatwierdzone (Dawid, 2026-12-19) |
| 2026-12-19 | T22: ustawienia motywu w `localStorage` (`learnter.theme`), stosowane w `src/main.tsx` przed pierwszym renderem; moduł `src/ui/theme/` (kontroler + kontekst), sekcja „Wygląd” jako ostatnia w „Ustawieniach” | zatwierdzone (Dawid, 2026-12-19) |
| 2026-12-19 | T22: pięć akcentów (niebieski, fioletowy, morski, pomarańczowy, różowy) z wartościami dla jasnego i ciemnego motywu w jednej palecie TS sprawdzanej testem kontrastu WCAG; heatmapa podąża za akcentem (`color-mix`) | zatwierdzone (Dawid, 2026-12-19) |
| 2026-12-19 | T26: statystyki w oknie otwieranym z „Podsumowania” (ekran główny bez zmian); nowa usługa `stats` i czyste funkcje w `src/domain/stats.ts`; pory dnia: rano 5–12, popołudnie 12–17, wieczór 17–22, noc 22–5, okno 30 dni | zatwierdzone (Dawid, 2026-12-19) |
| 2026-12-19 | T26: średnia tygodniowa liczona z tygodni zakończonych, od pierwszego tygodnia z nauką (wiodące puste tygodnie pominięte) | zatwierdzone (Dawid, 2026-12-19) |
| 2026-12-19 | T27: repozytorium `Learnter` (zmiana nazwy przez Dawida); baza buildu na Pages = `/${{ github.event.repository.name }}/`; stara ścieżka `/LLLearnter/` przestaje działać, dane na iPhonie przenoszone eksportem i importem kopii; `BACKUP_FORMAT` i nazwa bazy bez zmian | zatwierdzone (Dawid, 2026-12-19) |
| 2026-12-19 | T28: „Dodaj notatkę” w karcie „Sesja” otwiera okno (przedmiot + treść) i zapisuje `ReviewTopic` przez istniejące `topics.add`; bez zmian modelu i `src/app/`; domyślny przedmiot = przedmiot trwającej sesji, inaczej jak w „Start sesji” | zatwierdzone (Dawid, 2026-12-19) |
| 2026-12-24 | T29: notatki przedmiotu jako osobna trasa `#/przedmiot/<id>/notatki` bez timera; wejścia: „Notatki” w karcie „Sesja”, w „Ustawieniach” i w widoku przedmiotu | zatwierdzone (merge PR #82) |
| 2026-12-24 | T29: opanowane zagadnienia widoczne i możliwe do przywrócenia w widoku notatek (zastępuje decyzję T14 o ich ukryciu); edycja i usuwanie nadal tylko dla otwartych | zatwierdzone (merge PR #82) |
| 2026-12-24 | T29: przedmiot zarchiwizowany ma podgląd i odznaczanie, dodawanie dopiero po przywróceniu; bez zmian modelu, `DB_VERSION` i `Backup` | zatwierdzone (merge PR #82) |
| 2026-12-24 | Tymczasowo Architekt pełni też rolę Budowniczego (limity narzędzia Budowniczego); specyfikacja i wdrożenie w jednym PR, merge nadal robi Dawid | zatwierdzone (Dawid, 2026-12-24) |
| 2026-12-24 | T30: wygląd dopracowywany wg skilla `apple-design` (emilkowalski/skills); pierwszy zakres: reakcja na dotyk i okna. Nagłówek, hierarchia przycisków i typografia poza T30 | zatwierdzone (Dawid, 2026-12-24) |
| 2026-12-24 | T30: `Dialog` dostaje wymagany `title` i sam rysuje `h2` na pasku; okna zamykają się natywnie od razu, a animację wyjścia pokazuje obojętny (`inert`) element z `data-closing`; tło przyciemnia `.app-dialog-scrim` zamiast `::backdrop`; tylko CSS, bez biblioteki animacji i bez gestu przeciągania | propozycja (akceptacja = merge PR) |
