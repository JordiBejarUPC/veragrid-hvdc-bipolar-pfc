"""Make the repository engine importable for standalone trunk test runs."""

from pathlib import Path
import sys

ENGINE_SOURCE = Path(__file__).resolve().parents[3] / "src"
if str(ENGINE_SOURCE) not in sys.path:
    sys.path.insert(0, str(ENGINE_SOURCE))
