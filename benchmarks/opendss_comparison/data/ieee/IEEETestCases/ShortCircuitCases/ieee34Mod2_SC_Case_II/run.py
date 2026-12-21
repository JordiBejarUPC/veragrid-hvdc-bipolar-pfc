"""Run this OpenDSS comparison."""

from pathlib import Path
import runpy


def main() -> None:
    """Run the case and update the local report and tables."""
    directory: Path = Path(__file__).resolve().parent
    benchmark: Path = (directory / '../../../../../benchmark.py').resolve()
    master: Path = (directory / '../ieee34Mod2_SC_Case_II.dss').resolve()
    namespace: dict[str, object] = runpy.run_path(str(benchmark))
    namespace["main"](["--case", str(master), "--output", str(directory / "summary.csv")])


if __name__ == "__main__":
    main()
