import sys
from pathlib import Path

# Make the learnter package (in the repository root) importable from the tests.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
