"""
Start Learnter: the Textual app when it is installed, otherwise the plain CLI.

    python -m learnter            # TUI (falls back to CLI without Textual)
    python -m learnter --cli      # always the plain text menu
    python -m learnter --data X   # use another data file
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .core.storage import StudyLog

# Next to the project folder, where the original learnter.py kept it.
DEFAULT_DATA_FILE = Path(__file__).resolve().parent.parent / "study_log.json"


def data_path(cli_value: str | None) -> Path:
    return Path(cli_value or os.environ.get("LEARNTER_DATA") or DEFAULT_DATA_FILE)


def use_utf8_streams() -> None:
    """Polish letters and box characters need UTF-8 even when output is piped on
    Windows; piped input (scripts, tests) is read as UTF-8 too."""
    streams = [sys.stdout, sys.stderr] + ([] if sys.stdin and sys.stdin.isatty() else [sys.stdin])
    for stream in streams:
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def main(argv: list[str] | None = None) -> None:
    use_utf8_streams()
    parser = argparse.ArgumentParser(prog="learnter", description="Learnter: śledzenie czasu nauki.")
    parser.add_argument("--cli", action="store_true", help="tekstowe menu zamiast aplikacji Textual")
    parser.add_argument("--data", metavar="PLIK", help="ścieżka do study_log.json "
                        "(domyślnie zmienna LEARNTER_DATA albo plik w folderze projektu)")
    args = parser.parse_args(argv)

    log = StudyLog(data_path(args.data))

    if not args.cli:
        try:
            from .ui.tui.app import LearnterApp
        except ImportError:
            print("Textual nie jest zainstalowany, uruchamiam tryb tekstowy. "
                  "Pełna aplikacja: pip install textual\n")
        else:
            LearnterApp(log).run()
            return

    from .ui import cli
    try:
        cli.main(log)
    except KeyboardInterrupt:
        print("\nPa!")


if __name__ == "__main__":
    main()
