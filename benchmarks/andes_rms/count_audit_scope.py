"""Count RMS source files and report citations without equating them to models."""
from pathlib import Path
import re

import pandas as pd


def main() -> None:
    """Save a reproducible file-level inventory and conservative citation count.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parents[2]
    rms: Path = root / 'src/VeraGridEngine/Templates/Rms'
    report: Path = rms / 'VERAGRID_RMS_ANDES_AUDIT.md'
    lines: list[str] = report.read_text().splitlines()
    # Inventory tables list every file, so exclude table rows from the citation count.
    prose: str = '\n'.join(line for line in lines if not line.startswith('|'))
    cited: set[str] = set(re.findall(r'(?<![\w/])([\w]+/[\w]+\.py)(?=[:`\s,\)])', prose))
    files: list[Path] = sorted(path for path in rms.rglob('*.py') if '__pycache__' not in path.parts)
    relative: list[str] = list(path.relative_to(rms).as_posix() for path in files)
    flags: list[bool] = list(path in cited for path in relative)
    frame: pd.DataFrame = pd.DataFrame(dict(path=relative, explicitly_cited_in_prose=flags))
    frame.to_csv(Path(__file__).resolve().parent / 'audit_file_citations.csv', index=False)
    assert len(relative) == len(set(relative))
    print('RMS Python files:', len(relative))
    print('Files explicitly cited in non-table report prose:', sum(flags))
    print('Citation is not proof of model verification, and files are not model counts.')


if __name__ == '__main__':
    main()
else:
    pass
