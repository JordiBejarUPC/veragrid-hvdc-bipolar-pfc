"""Exercise the PFD statistics command on a supplied model."""

from pathlib import Path
import subprocess
import sys


def test_example_statistics_command() -> None:
    """Print the 14-bus conversion and its unresolved-reference count.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parents[2]
    model: Path = Path(__file__).resolve().parent / "14 Bus System.pfd"
    result: subprocess.CompletedProcess[str] = subprocess.run(
        [sys.executable, "-m", "trunk.power_factory_api.pfd_examples_stats", str(model)],
        cwd=root, capture_output=True, text=True, check=True)
    assert "Missing references" in result.stdout
    row: str = next(line for line in result.stdout.splitlines() if line.startswith("14 Bus System.pfd"))
    assert row.split()[3:] == ["14", "16", "7", "12", "5", "0", "9"]
