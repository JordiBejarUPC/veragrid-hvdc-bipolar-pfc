"""Run the SVC workflow against this checkout without environment-variable overrides."""
import runpy
import sys
from pathlib import Path


def main() -> None:
    """Select the sibling workflow and repository source directory explicitly.

    :return: None.
    """
    script: Path = Path(__file__).resolve().with_name('validate_svc.py')
    source: Path = script.parents[3] / 'src'
    sys.path.insert(0, str(source))
    sys.argv[0] = str(script)
    runpy.run_path(str(script), run_name='__main__')


if __name__ == '__main__':
    main()
else:
    pass
