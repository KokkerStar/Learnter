# Learnter

Konsolowy minutnik do nauki w stylu Forest. Wybierz przedmiot, uruchom odliczanie i skup się.
Każda sesja trafia do `study_log.json`, a Ty możesz zobaczyć czas nauki na przedmiot
i mapę dni nauki w stylu GitHuba.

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
   co najmniej minutę, możesz zapisać ten czas.
2. **Statystyki przedmiotów**: łączny czas, udział i liczba sesji dla każdego przedmiotu,
   a także czas dzisiaj i w tym tygodniu.
3. **Mapa dni nauki**: ostatni rok (albo tyle, ile zmieści terminal), jeden kwadrat na dzień,
   od ciemnej do jasnej zieleni dla 0, poniżej 30 min, poniżej 1 h, poniżej 2 h i 2 h+.
   Pokazuje obecną i najdłuższą serię. Można ją zawęzić do jednego przedmiotu.
4. **Zarządzaj przedmiotami**: dodawanie i usuwanie przedmiotów. Usunięcie przedmiotu
   zachowuje jego dawne sesje.

Na pytania tak/nie odpowiadasz `t` lub `n` (działa też `y`).

## Plik z danymi

`study_log.json` leży obok skryptu:

```json
{
  "version": 1,
  "subjects": ["Analiza Matematyczna", "Fizyka", "Język Angielski"],
  "sessions": [
    {
      "date": "2026-12-04",
      "start": "2026-12-04T18:00:00",
      "subject": "Fizyka",
      "duration_seconds": 1500,
      "planned_seconds": 1500,
      "completed": true
    }
  ]
}
```

- `date`: dzień rozpoczęcia sesji (używany przez mapę).
- `duration_seconds`: faktyczny czas nauki; `planned_seconds`: ustawione odliczanie.
- `completed`: `false`, gdy przerwałeś sesję wcześniej i mimo to ją zapisałeś.

Plik jest zapisywany atomowo, więc awaria nigdy nie zostawi go w połowie zapisanego. Jeśli
kiedyś się uszkodzi, zostanie przeniesiony jako `study_log.broken-<znacznik czasu>.json`
i zacznie się nowy dziennik.

## Testy

Testy korzystają z pytest (potrzebny tylko do developmentu, sam program go nie wymaga):

```powershell
pip install pytest
python -m pytest
```
