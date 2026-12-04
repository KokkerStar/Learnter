import sys
from pathlib import Path

# Make learnter.py (in the repository root) importable from the tests.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
