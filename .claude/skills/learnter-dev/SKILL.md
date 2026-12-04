---
name: learnter-dev
description: How to work on Learnter (study tracker): where the core and the Textual/CLI interfaces live, how to run tests and the app safely, and the study_log.json compatibility rules. Use before changing code, adding a view or touching the data format in this repo.
---

# Working on Learnter

## Layout
- `learnter/core/`: business logic and storage. **Standard library only, never prints or reads input.**
  Report problems through exceptions or `StudyLog.warning`. Pure calculations go in `stats.py`.
- `learnter/ui/cli.py`: plain numbered menu (stdlib only), fallback when Textual is missing.
- `learnter/ui/tui/`: Textual app. `app.py` (navigation, status bar, `save()` and `data_changed()`),
  one `*_view.py` per view (subclass `View`, implement `refresh_data()`), `screens.py` (Confirm/Prompt
  modals), `learnter.tcss` (all styling).
- The app's study log is `app.study`, **not** `app.log` (that is Textual's logger).
- Every change to data in the TUI goes through `self.app.save(fn, *args)`: it catches read-only,
  validation and disk errors, shows a notification and redraws all views.
- UI text is Polish. Use `core.formatting.plural` / `days_pl` / `sessions_pl` for counts and
  `parse_due` / `format_due_text` for task due dates.

## Commands (PowerShell, from the repo root)
- Tests: `.venv\Scripts\python -m pytest -q`
- TUI: `.venv\Scripts\python -m learnter --data $env:TEMP\learnter-demo.json`
- CLI: `.venv\Scripts\python -m learnter --cli --data ...`
- Dev console (prints, logs, messages): `.venv\Scripts\textual console` in one terminal and
  `$env:TEXTUAL="devtools"; .venv\Scripts\python -m learnter --data ...` in another.

**Never run the app or scripts against the real `study_log.json` in the repo root**: it is the
user's personal data. Always pass `--data` with a temporary file.

## Tests (TDD)
- Write the failing test first. Core tests use `tmp_path`; never touch the real data file.
- TUI tests use `app.run_test(size=(120, 40))` and Pilot. Inject a fake clock
  (`LearnterApp(study, clock=fake)`) and advance it instead of sleeping; then `await pilot.pause(0.4)`
  so the 0.25 s ticker runs.
- Widget ids must be unique across the whole app (a view id like `heatmap` once clashed with a child).
- To look at a view: `app.save_screenshot("x.svg")` inside `run_test`, serve the folder over
  `http://127.0.0.1` and open it in the browser pane.

## study_log.json rules
- Current format is v2 (`DATA_VERSION` in `core/storage.py`): `tasks` with **integer** ids that are
  never reused (`next_task_id`), optional `due` ("YYYY-MM-DD"), and `task_id` (int or null) on every
  session. v1 files must keep loading; the first v2 save makes `study_log.v1-backup.json`.
- New fields need defaults in `from_dict` so older files load. A broken task entry is skipped with a
  warning, not a reason to move the whole file aside.
- Unknown top-level keys are preserved; a file with a newer version is read-only.
- Bumping the version: add a migration test (old file -> load -> save -> same sessions and totals)
  before changing `DATA_VERSION`.
