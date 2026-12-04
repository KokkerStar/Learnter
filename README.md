# Learnter

Minutnik do nauki w stylu Forest. Wybierz przedmiot (i opcjonalnie zadanie), uruchom odliczanie
i skup się. Każda sesja trafia do `study_log.json`, a Ty możesz zobaczyć czas nauki na
przedmiot i mapę dni nauki w stylu GitHuba oraz prowadzić listę zadań do nauki z terminami.

Są dwa interfejsy na tym samym rdzeniu i tym samym pliku danych:

- **Aplikacja w terminalu (Textual)**: boczne menu, skróty klawiszowe, okna dialogowe, timer
  z pauzą, który działa dalej, gdy przeglądasz inne widoki.
- **Menu tekstowe**: tylko biblioteka standardowa Pythona, nic nie trzeba instalować.

## Uruchomienie

Bez instalacji (menu tekstowe):

```powershell
python learnter.py
```

Pełna aplikacja Textual:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e .[tui]
.venv\Scripts\python -m learnter
```

Wymaga Pythona 3.10 lub nowszego. Bez Textual `python -m learnter` też uruchamia menu tekstowe.

| Opcja | Działanie |
|---|---|
| `--cli` | zawsze menu tekstowe |
| `--data PLIK` | inny plik danych (albo zmienna `LEARNTER_DATA`) |

W menu tekstowym `NO_COLOR=1` wyłącza kolory.

## Przedmioty na start

Przy pierwszym uruchomieniu (gdy nie ma jeszcze `study_log.json`) lista przedmiotów to:
Analiza Matematyczna, Logika Matematyczna, Informatyka i Programowanie w Języku Python,
Fizyka i Język Angielski. Własne przedmioty dopisujesz w widoku/menu przedmiotów albo, w menu
tekstowym, wpisując nową nazwę przy starcie sesji.

## Aplikacja Textual

| Klawisz | Gdzie | Działanie |
|---|---|---|
| `1`–`5` | wszędzie | Timer · Statystyki · Heatmapa · Przedmioty · Zadania |
| `s` / `p` / `x` | Timer | start / pauza i wznowienie / przerwanie |
| `a` / `r` / `d` | Przedmioty | dodaj / zmień nazwę / usuń |
| `n`, `Spacja`, `u` lub `Enter`, `d` | Zadania | nowe / zrobione (lub z powrotem otwarte) / ucz się / usuń |
| `?` | wszędzie | panel skrótów |
| `q`, `Ctrl+Q` | wszędzie | wyjście (w trakcie sesji pyta, czy zapisać czas) |
| `Ctrl+P` | wszędzie | paleta poleceń (m.in. zmiana motywu) |

- **Timer**: przedmiot, długość (`25`, `45m`, `1h30`, `1:30`) i opcjonalnie otwarte zadanie
  (wybór zadania ustawia też jego przedmiot). Przerwaną sesję można zapisać, jeśli trwała co
  najmniej minutę; po ukończonej sesji z zadaniem aplikacja pyta, czy zadanie jest zrobione.
- **Statystyki**: razem, dziś, ten tydzień, seria oraz tabela czasu, udziału i sesji na przedmiot.
- **Heatmapa**: dopasowana do szerokości okna, z filtrem przedmiotu.
- **Przedmioty**: czas, sesje i otwarte zadania na przedmiot. Zmiana nazwy zmienia ją też w
  dawnych sesjach i zadaniach; usunięcie z listy zostawia historię. Literówka przy dodawaniu
  wywołuje pytanie „Czy chodziło o…?”.
- **Zadania**: nazwa, przedmiot i termin w jednym wierszu (Enter dodaje). Otwarte zadania są
  posortowane po terminie, przeterminowane na czerwono, zrobione na dole.

## Menu tekstowe

1. **Rozpocznij sesję nauki**: wybierz przedmiot numerem lub nazwą (przy literówce program
   podpowie „Czy chodziło o…”, a nieznaną nazwę można dodać jako nowy przedmiot), potem podaj
   długość, np. `25`, `45m`, `1h30` lub `1:30`. **Ctrl+C** przerywa sesję; jeśli uczyłeś się
   co najmniej minutę, możesz zapisać ten czas. Jeśli przedmiot ma otwarte zadania, program
   zapyta, nad którym pracujesz (Enter = bez zadania), a po ukończonej sesji, czy zadanie
   jest już zrobione.
2. **Statystyki przedmiotów**: łączny czas, udział i liczba sesji dla każdego przedmiotu,
   a także czas dzisiaj i w tym tygodniu.
3. **Mapa dni nauki**: ostatni rok (albo tyle, ile zmieści terminal), jeden kwadrat na dzień,
   od ciemnej do jasnej zieleni dla 0, poniżej 30 min, poniżej 1 h, poniżej 2 h i 2 h+.
   Pokazuje obecną i najdłuższą serię. Można ją zawęzić do jednego przedmiotu.
4. **Zarządzaj przedmiotami**: dodawanie i usuwanie przedmiotów. Usunięcie przedmiotu
   zachowuje jego dawne sesje.
5. **Zadania**: lista otwartych zadań z przedmiotem, terminem i czasem nauki (przeterminowane
   na czerwono, najbliższy termin na górze). Tu dodajesz zadania, odhaczasz zrobione, usuwasz
   je i przeglądasz ostatnie 20 zrobionych. W głównym menu widać liczbę otwartych zadań.

Termin wpisujesz jako `10.12`, `10.12.2026`, `2026-12-10`, `dziś`, `jutro`, `pojutrze`
albo `+3` (za 3 dni); pusty oznacza brak terminu. Data bez roku, która już minęła, oznacza
przyszły rok. Usunięcie zadania nie usuwa jego sesji. Na pytania tak/nie odpowiadasz `t` lub
`n` (działa też `y`).

## Plik z danymi

Domyślnie `study_log.json` leży w folderze projektu (obok `learnter.py`):

```json
{
  "version": 2,
  "subjects": ["Analiza Matematyczna", "Fizyka", "Język Angielski"],
  "sessions": [
    {
      "date": "2026-12-04",
      "start": "2026-12-04T18:00:00",
      "subject": "Fizyka",
      "duration_seconds": 1500,
      "planned_seconds": 1500,
      "completed": true,
      "task_id": 1
    }
  ],
  "tasks": [
    {
      "id": 1,
      "title": "Rozdział 3",
      "subject": "Fizyka",
      "due": "2026-12-10",
      "done": false,
      "created": "2026-12-04T17:55:00",
      "done_at": null
    }
  ],
  "next_task_id": 2
}
```

- `date`: dzień rozpoczęcia sesji (używany przez mapę).
- `duration_seconds`: faktyczny czas nauki; `planned_seconds`: ustawione odliczanie.
- `completed`: `false`, gdy przerwałeś sesję wcześniej i mimo to ją zapisałeś.
- `task_id`: zadanie, nad którym pracowałeś w tej sesji, albo `null`.
- `tasks`: zadania; `subject` i `due` mogą być `null`, `done_at` to moment odhaczenia.
- `next_task_id`: numer dla następnego zadania. Numery nigdy się nie powtarzają, więc sesje
  usuniętego zadania nie trafią do nowego.

Pliki w starszej wersji 1 (bez zadań) wczytują się bez zmian i przy następnym zapisie
przechodzą na wersję 2; wcześniej Learnter kopiuje je do `study_log.v1-backup.json`.
Uszkodzony wpis zadania jest pomijany z ostrzeżeniem, a reszta dziennika wczytuje się
normalnie. Nieznane klucze najwyższego poziomu są zachowywane, a plik z nowszej wersji
programu jest otwierany tylko do odczytu.

Plik jest zapisywany atomowo, więc awaria nigdy nie zostawi go w połowie zapisanego. Jeśli
kiedyś się uszkodzi, zostanie przeniesiony jako `study_log.broken-<znacznik czasu>.json`
i zacznie się nowy dziennik.

## Struktura kodu

```
learnter/
  core/            logika i zapis: tylko biblioteka standardowa, nic nie wypisuje
    models.py      Session, Task, domyślne przedmioty i limity
    storage.py     StudyLog: odczyt/zapis, v1 → v2, przedmioty, zadania
    stats.py       sumy, dni, serie, siatka heatmapy
    timer.py       FocusTimer z pauzą (zegar wstrzykiwany, testy nie czekają)
    formatting.py  czasy, parsowanie minut i terminów, polska odmiana
  ui/cli.py        menu tekstowe
  ui/tui/          aplikacja Textual: app.py, widoki *_view.py, screens.py, learnter.tcss
  __main__.py      wybór interfejsu
learnter.py        uruchamia pakiet (dawny jednoplikowy skrypt)
tests/             pytest: rdzeń, zgodność z v1, menu tekstowe, aplikacja Textual (Pilot)
```

## Testy

```powershell
.venv\Scripts\python -m pip install -e .[dev]
.venv\Scripts\python -m pytest
```

Bez Textual testy aplikacji Textual są pomijane, reszta działa z samym pytest.
