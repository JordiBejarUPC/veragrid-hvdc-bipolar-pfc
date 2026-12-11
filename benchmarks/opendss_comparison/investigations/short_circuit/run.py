"""Reproduce the OpenDSS fault-study investigation exports."""

import argparse
import re
import subprocess
from pathlib import Path


def main() -> None:
    """Run the saved OpenDSS scripts in their respective case directories.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--opendss', type=Path,
                        default=root / '../../../../../../GitHub/OpenDSS-C/OpenDSSC')
    executable: Path = parser.parse_args().opendss.resolve()
    cases: tuple[tuple[str, tuple[str, ...]], ...] = (
        ('constant_pq', ('inspect.dss', 'repeat.dss', 'explicit_3ph.dss', 'explicit_lg.dss', 'explicit_ll.dss')),
        ('constant_impedance', ('inspect.dss', 'explicit_3ph.dss', 'explicit_lg.dss', 'explicit_ll.dss')),
        ('no_load', ('inspect.dss', 'explicit_3ph.dss', 'explicit_lg.dss', 'explicit_ll.dss')),
        ('13_original', ('inspect_repeat.dss',)),
        ('13_fixed_controls', ('inspect_repeat.dss', 'explicit_lg1.dss', 'explicit_lg2.dss', 'explicit_lg3.dss')),
        ('37Bus', ('inspect_repeat.dss', 'explicit_lg1.dss', 'explicit_lg2.dss', 'explicit_lg3.dss')),
    )
    for case, scripts in cases:
        for script in scripts:
            process: subprocess.CompletedProcess[str] = subprocess.run(
                [str(executable), 'compile ' + script], cwd=root / case,
                capture_output=True, text=True, timeout=60, check=False)
            if process.returncode != 0 or re.search(r'(?im)^\d+\s+OpenDSS\s*$', process.stdout):
                raise RuntimeError(f'{case}/{script}: {process.stdout[-1000:]} {process.stderr[-1000:]}')
            else:
                print(f'{case}/{script}: completed', flush=True)


if __name__ == '__main__':
    main()
