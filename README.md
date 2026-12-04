# Learnter

A Forest-style study timer for the terminal. Pick a subject, start a countdown, stay focused.
Every session is saved to `study_log.json`, and you can see your time per subject and a
GitHub-style heatmap of your study days.

Pure Python standard library: nothing to install.

## Run it

```powershell
python learnter.py
```

Needs Python 3.10 or newer. Works in Windows Terminal, PowerShell and any ANSI terminal.
Set `NO_COLOR=1` to get a plain, colourless display.

## Menu

1. **Start a study session**: choose a subject by number or name (typos get a "did you mean"
   suggestion, unknown names can be added as new subjects), then set a length such as `25`,
   `45m`, `1h30` or `1:30`. Press **Ctrl+C** to give up early; you can still save the time
   you studied if it was at least a minute.
2. **Statistics per subject**: total time, share and number of sessions for each subject,
   plus today and this week.
3. **Heatmap of study days**: the last year (or as much as fits your terminal), one square
   per day, darker to brighter green for 0, under 30 min, under 1 h, under 2 h and 2 h+.
   Shows current and longest streak. Can be filtered to one subject.
4. **Manage subjects**: add or remove subjects. Removing one keeps its past sessions.

## Data file

`study_log.json` sits next to the script:

```json
{
  "version": 1,
  "subjects": ["Math", "Programming", "English"],
  "sessions": [
    {
      "date": "2026-12-04",
      "start": "2026-12-04T18:00:00",
      "subject": "Math",
      "duration_seconds": 1500,
      "planned_seconds": 1500,
      "completed": true
    }
  ]
}
```

- `date`: the day the session started (used by the heatmap).
- `duration_seconds`: time actually studied; `planned_seconds`: the countdown you set.
- `completed`: `false` when you stopped early and chose to save anyway.

The file is written atomically, so a crash never leaves it half written. If it ever gets
corrupted, it is moved aside as `study_log.broken-<timestamp>.json` and a fresh log starts.
