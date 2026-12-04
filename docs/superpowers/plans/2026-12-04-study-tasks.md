# Zadania do nauki (study tasks) – plan implementacji

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Cel:** Lista zadań do nauki (np. „Rozdział 3 z fizyki”, termin w piątek), które można przypiąć do przedmiotu, odhaczać i z którymi można łączyć sesje minutnika, żeby widzieć, ile czasu poszło na każde zadanie.

**Architektura:** Wszystko zostaje w jednym pliku `learnter.py`, zgodnie z obecną strukturą projektu. Nowa klasa danych `Task` obok `Session`, nowe metody w `StudyLog`, nowa pozycja menu „5 Zadania”. Plik `study_log.json` dostaje wersję 2 z listą `tasks`; pliki w wersji 1 wczytują się bez zmian.

**Technologie:** Python 3.10+, tylko biblioteka standardowa. Testy: pytest (tylko do developmentu), katalog `tests/`.

**Specyfikacja:** sekcja „Założenia” poniżej (osobnej specyfikacji nie ma; to decyzje do Twojej akceptacji).

## Założenia (do akceptacji)

1. Zadanie ma: `id` (liczba, nigdy nie używana ponownie), `title`, opcjonalny `subject`, opcjonalny termin `due` (`RRRR-MM-DD`), `done`, `created` i `done_at` (data i czas ISO).
2. Sesja może być przypisana do zadania: nowe pole `Session.task_id` (`None` = bez zadania). Czas spędzony na zadaniu = suma sesji z tym `task_id`.
3. Menu „5 Zadania”: 1 Dodaj, 2 Oznacz jako zrobione, 3 Usuń, 4 Pokaż zrobione, 0 Wróć. Lista otwartych zadań pokazuje się po wejściu.
4. Kolejność listy: najpierw po terminie (najbliższe i przeterminowane na górze), potem zadania bez terminu, w kolejności dodania.
5. Termin wpisuje się jako `2026-12-10`, `10.12`, `10.12.2026`, `dziś`/`dzisiaj`, `jutro` albo `+3` (za 3 dni). Enter = bez terminu.
6. Przy starcie sesji, jeśli wybrany przedmiot ma otwarte zadania, program pyta o zadanie (Enter = bez zadania). Po ukończonej sesji pyta „Czy zadanie … jest skończone?” (domyślnie nie).
7. Usunięcie zadania nie usuwa sesji; ich czas zostaje w statystykach przedmiotu.
8. Główne menu pokazuje liczbę otwartych zadań: `5  Zadania (3 otwarte)`.

## Global Constraints

- Tylko biblioteka standardowa w `learnter.py`; pytest wyłącznie w testach.
- Cały tekst interfejsu po polsku; liczebniki przez `plural(count, one, few, many)`.
- `DATA_VERSION = 2`; plik w wersji 1 (bez `tasks`, sesje bez `task_id`) musi się wczytać bez utraty danych.
- Zapis zostaje atomowy (`StudyLog.save`).
- Python 3.10+.

## Review Focus

1. Plik w wersji 1 z prawdziwymi sesjami: po wczytaniu i zapisie wszystkie sesje są nietknięte, `tasks == []`. → Task 1.
2. Ręcznie zepsuty wpis zadania (np. bez `title`) nie może przenieść całego dziennika do `.broken`: zły wpis jest pomijany, reszta się wczytuje. → Task 1.
3. Po usunięciu zadania nowe zadanie nie dostaje jego `id` (inaczej stare sesje „przeskoczyłyby” na nowe zadanie). → Task 2.
4. Niemożliwa data (`31.02`, `2026-13-01`) daje `None`, a nie wyjątek. → Task 3.
5. Puste lub same spacje jako tytuł zadania są odrzucane. → Task 2.

---

### Task 1: Model danych i zapis w wersji 2

**Files:**
- Modify: `learnter.py` (sekcja „Data model and storage”)
- Test: `tests/test_storage.py`

**Interfaces:**
- Produces: `@dataclass Task(id: int, title: str, subject: str | None, due: str | None, done: bool, created: str, done_at: str | None)`; `Session.task_id: int | None = None` (ostatnie pole, z domyślną wartością); `StudyLog.tasks: list[Task]`; `DATA_VERSION = 2`.

- [x] **Step 1: Write the failing tests** (fixture `log` = `StudyLog(tmp_path / "study_log.json")`)

```python
def test_v1_file_loads_with_no_tasks(tmp_path):
    path = tmp_path / "study_log.json"
    path.write_text(json.dumps({"version": 1, "subjects": ["Fizyka"], "sessions": [V1_SESSION]}), encoding="utf-8")
    log = StudyLog(path)
    assert log.tasks == []
    assert log.sessions[0].task_id is None
    log.save()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["version"] == 2 and data["tasks"] == []
    assert data["sessions"][0]["duration_seconds"] == V1_SESSION["duration_seconds"]

def test_tasks_round_trip(tmp_path): ...  # zapis Task i Session(task_id=1), ponowne wczytanie, równość

def test_broken_task_entry_is_skipped(tmp_path):
    # tasks: [{"id": 1}, poprawny_wpis]; sesje poprawne
    log = StudyLog(path)
    assert [t.id for t in log.tasks] == [2]
    assert len(log.sessions) == 1
    assert not list(tmp_path.glob("*.broken-*"))
```

- [x] **Step 2: Run:** `python -m pytest tests/test_storage.py -v` → FAIL (`Task` nie istnieje).
- [x] **Step 3: Implement** `Task`, `Session.task_id`, `StudyLog._task_from_dict(item: dict) -> Task` (rzuca `KeyError/ValueError/TypeError` dla złego wpisu), w `load()` pomijaj złe wpisy zadań pojedynczo i wypisz jedno ostrzeżenie `! Pominięto N uszkodzonych zadań.`; `save()` zapisuje `"tasks"`.
- [x] **Step 4: Run:** `python -m pytest -v` → PASS (także stare testy).
- [x] **Step 5: Commit:** `feat(tasks): store tasks in study_log.json (version 2)`

### Task 2: Operacje na zadaniach w StudyLog

**Files:**
- Modify: `learnter.py` (klasa `StudyLog`, nowa podsekcja `# -- tasks --`)
- Test: `tests/test_tasks.py`

**Interfaces:**
- Consumes: `Task`, `StudyLog.tasks` z Task 1.
- Produces:
  - `StudyLog.add_task(title: str, subject: str | None = None, due: date | None = None) -> Task` – rzuca `ValueError` dla pustego tytułu; `id` z licznika `next_task_id` zapisanego w pliku (i większe od każdego id użytego w zadaniach i sesjach); zapisuje.
  - `StudyLog.find_task(task_id: int) -> Task | None`
  - `StudyLog.complete_task(task_id: int, when: datetime | None = None) -> Task` – ustawia `done=True`, `done_at`; zapisuje.
  - `StudyLog.delete_task(task_id: int) -> None` – zapisuje; sesje bez zmian.
  - `StudyLog.open_tasks(subject: str | None = None) -> list[Task]` – posortowane wg założenia 4.
  - `StudyLog.seconds_by_task() -> dict[int, int]`

- [x] **Step 1: Write the failing tests**

```python
def test_add_task_assigns_increasing_ids(log):
    assert log.add_task("A").id == 1
    assert log.add_task("B").id == 2

def test_deleted_id_is_never_reused(log):
    first = log.add_task("A"); log.add_task("B")
    log.delete_task(2)
    assert log.add_task("C").id == 3

def test_id_skips_task_ids_still_used_by_sessions(log):
    # sesja z task_id=7, brak zadań -> nowe zadanie dostaje id 8

@pytest.mark.parametrize("title", ["", "   "])
def test_empty_title_rejected(log, title):
    with pytest.raises(ValueError):
        log.add_task(title)

def test_open_tasks_sorted_by_due_then_creation(log):
    # zadania: bez terminu, due=10.12, due=05.12 -> kolejność [05.12, 10.12, bez terminu]

def test_open_tasks_filters_subject_and_hides_done(log): ...
def test_complete_task_sets_done_at(log): ...
def test_seconds_by_task_sums_sessions(log): ...
def test_delete_task_keeps_sessions(log): ...
```

- [x] **Step 2: Run:** `python -m pytest tests/test_tasks.py -v` → FAIL.
- [x] **Step 3: Implement** metody z bloku Interfaces. Tytuł normalizuj tak jak nazwy przedmiotów (`" ".join(title.split())`). Klucz sortowania: `(t.due is None, t.due or "", t.id)`.
- [x] **Step 4: Run:** `python -m pytest -v` → PASS.
- [x] **Step 5: Commit:** `feat(tasks): add, complete, delete and list tasks`

### Task 3: Wpisywanie i wyświetlanie terminów

**Files:**
- Modify: `learnter.py` (sekcja „Small terminal helpers”)
- Test: `tests/test_due.py`

**Interfaces:**
- Produces: `parse_due(text: str, today: date) -> date | None`; `format_due(due: date, today: date) -> str`.

- [x] **Step 1: Write the failing tests**

```python
TODAY = date(2026, 12, 4)

@pytest.mark.parametrize(("text", "expected"), [
    ("2026-12-10", date(2026, 12, 10)),
    ("10.12", date(2026, 12, 10)),
    ("10.12.2026", date(2026, 12, 10)),
    ("3.01", date(2027, 1, 3)),        # dzień już minął w tym roku -> przyszły rok
    ("dziś", TODAY), ("dzisiaj", TODAY), ("Jutro", date(2026, 12, 5)),
    ("+3", date(2026, 12, 7)),
])
def test_parse_due_accepts(text, expected):
    assert parse_due(text, TODAY) == expected

@pytest.mark.parametrize("text", ["31.02", "2026-13-01", "kiedyś", "+", "-2"])
def test_parse_due_rejects(text):
    assert parse_due(text, TODAY) is None

@pytest.mark.parametrize(("due", "expected"), [
    (date(2026, 12, 4), "dziś"),
    (date(2026, 12, 5), "jutro"),
    (date(2026, 12, 9), "za 5 dni"),
    (date(2026, 12, 3), "po terminie 1 dzień"),
    (date(2026, 11, 30), "po terminie 4 dni"),
])
def test_format_due(due, expected):
    assert format_due(due, TODAY) == expected
```

- [x] **Step 2: Run:** `python -m pytest tests/test_due.py -v` → FAIL.
- [x] **Step 3: Implement** obie funkcje; niemożliwe daty łap przez `ValueError` z konstruktora `date`. Dla „za N dni” i „po terminie N …” użyj `plural(n, "dzień", "dni", "dni")`.
- [x] **Step 4: Run:** `python -m pytest -v` → PASS.
- [x] **Step 5: Commit:** `feat(tasks): parse and show due dates in Polish`

### Task 4: Menu „Zadania”

**Files:**
- Modify: `learnter.py` (nowa sekcja „Managing tasks” przed „Main menu”, wpis w `MENU`, etykieta w `main()`)
- Test: `tests/test_tasks_menu.py`

**Interfaces:**
- Consumes: Task 2 i Task 3.
- Produces: `render_task_line(number: int, task: Task, spent: int, today: date) -> str`; `manage_tasks(log: StudyLog) -> None`; `MENU` dostaje `("5", "Zadania", manage_tasks)`.

- [x] **Step 1: Write the failing tests**

```python
def test_task_line_shows_subject_due_and_time():
    task = Task(1, "Rozdział 3", "Fizyka", "2026-12-05", False, "2026-12-01T10:00:00", None)
    line = render_task_line(1, task, 1500, date(2026, 12, 4))
    assert "Rozdział 3" in line and "Fizyka" in line and "jutro" in line and "25m" in line

def test_manage_tasks_add_then_complete(log, monkeypatch, capsys):
    answers = iter(["1", "Rozdział 3", "", "jutro", "2", "1", "0"])
    monkeypatch.setattr("builtins.input", lambda _p: next(answers))
    manage_tasks(log)
    assert log.tasks[0].done is True

def test_main_menu_shows_open_task_count(...)  # „Zadania (1 otwarte)”
```

- [x] **Step 2: Run:** `python -m pytest tests/test_tasks_menu.py -v` → FAIL.
- [x] **Step 3: Implement.** Dodawanie: tytuł, przedmiot przez istniejące `choose_subject(log)` (Enter = bez przedmiotu), termin przez `parse_due` z ponowieniem pytania przy błędzie (`Nie rozumiem terminu. Spróbuj 10.12, jutro albo +3.`). Odhaczanie/usuwanie: wybór numeru z wyświetlonej listy; usuwanie z `confirm(..., default=False)`. „Pokaż zrobione”: ostatnie 20 wg `done_at`. Licznik w menu: `plural(n, "otwarte", "otwarte", "otwartych")`.
- [x] **Step 4: Run:** `python -m pytest -v` → PASS.
- [x] **Step 5: Commit:** `feat(tasks): add tasks menu`

### Task 5: Sesje przypisane do zadań

**Files:**
- Modify: `learnter.py` (`start_session`)
- Test: `tests/test_session_tasks.py`

**Interfaces:**
- Consumes: `open_tasks`, `complete_task`, `Session.task_id`.
- Produces: `choose_task(log: StudyLog, subject: str) -> Task | None`.

- [ ] **Step 1: Write the failing tests** (`run_countdown` podmieniony przez `monkeypatch` na `lambda s, t: (t, True)`)

```python
def test_session_saved_with_chosen_task(log, monkeypatch): ...      # task_id == 1
def test_no_task_question_when_subject_has_none(log, monkeypatch): ...  # brak pytania, task_id None
def test_completed_session_can_close_task(log, monkeypatch): ...    # odpowiedź "t" -> done
def test_interrupted_session_does_not_ask_to_close(log, monkeypatch): ...
```

- [ ] **Step 2: Run:** `python -m pytest tests/test_session_tasks.py -v` → FAIL.
- [ ] **Step 3: Implement** `choose_task` (lista numerowana, `Zadanie (numer; Enter = bez zadania): `) i wywołanie po `choose_subject` w `start_session`; po ukończonej sesji `confirm(f"  Czy zadanie '{task.title}' jest skończone?", default=False)`.
- [ ] **Step 4: Run:** `python -m pytest -v` → PASS.
- [ ] **Step 5: Commit:** `feat(tasks): link study sessions to tasks`

### Task 6: README

**Files:**
- Modify: `README.md`

- [ ] **Step 1:** Dodaj punkt „5. Zadania” w sekcji Menu oraz pola `tasks` i `task_id` w przykładzie JSON (wersja 2), z jednym zdaniem o zgodności z plikami w wersji 1.
- [ ] **Step 2: Run:** `python -m pytest -v` → PASS; ręcznie `python learnter.py` na kopii z przykładowym plikiem v1.
- [ ] **Step 3: Commit:** `docs: describe study tasks`
