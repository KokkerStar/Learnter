# Learnter

Konsolowy minutnik do nauki w stylu Forest. Wybierz przedmiot, uruchom odliczanie i skup się.
Każda sesja trafia do `study_log.json`, a Ty możesz zobaczyć czas nauki na przedmiot
i mapę dni nauki w stylu GitHuba oraz prowadzić listę zadań do nauki z terminami.

Tylko biblioteka standardowa Pythona: nic nie trzeba instalować.

## Uruchomienie

```powershell
python learnter.py
```

Wymaga Pythona 3.10 lub nowszego. Działa w Windows Terminal, PowerShell i każdym terminalu ANSI.
Ustaw `NO_COLOR=1`, aby wyłączyć kolory.

## Przedmioty na start

Przy pierwszym uruchomieniu (gdy nie ma jeszcze `study_log.json`) lista przedmiotów to:
Analiza Matematyczna, Logika Matematyczna, Informatyka i Programowanie w Języku Python,
Fizyka i Język Angielski. Własne przedmioty dopisujesz w menu 4 albo wpisując nową nazwę
przy starcie sesji.

## Menu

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
   albo `+3` (za 3 dni); Enter oznacza brak terminu. Data bez roku, która już minęła,
   oznacza przyszły rok. Usunięcie zadania nie usuwa jego sesji.

Na pytania tak/nie odpowiadasz `t` lub `n` (działa też `y`).

## Plik z danymi

`study_log.json` leży obok skryptu:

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
przechodzą na wersję 2. Uszkodzony wpis zadania jest pomijany z ostrzeżeniem, a reszta
dziennika wczytuje się normalnie.

Plik jest zapisywany atomowo, więc awaria nigdy nie zostawi go w połowie zapisanego. Jeśli
kiedyś się uszkodzi, zostanie przeniesiony jako `study_log.broken-<znacznik czasu>.json`
i zacznie się nowy dziennik.

## Testy

Testy korzystają z pytest (potrzebny tylko do developmentu, sam program go nie wymaga):

```powershell
pip install pytest
python -m pytest
```
