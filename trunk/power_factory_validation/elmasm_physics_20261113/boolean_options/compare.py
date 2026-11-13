"""Summarize physical errors of the corrected native selector matrix."""
import json
from pathlib import Path
import numpy as np


def main() -> None:
    """Compare normalized native and local disturbed trajectories.

    :return: None.
    """
    directory: Path = Path(__file__).resolve().parent / 'fault_eighth'
    native: Path = Path(__file__).resolve().parent / 'native'
    records: list = list()
    for path in sorted(directory.glob('*_veragrid.csv')):
        label: str = path.name.split('_veragrid')[0].rsplit('_', 1)[0]
        local: np.ndarray = np.genfromtxt(path, delimiter=',', names=True)
        expected: np.ndarray = np.genfromtxt(native / (label + '_fault_powerfactory.csv'), delimiter=',', names=True)
        keep: np.ndarray = np.r_[np.flatnonzero(np.diff(expected['time_s']) > 1e-10), len(expected) - 1]
        expected = expected[keep]
        mask: np.ndarray = (np.abs(local['time_s'] - .1) > .002) & (np.abs(local['time_s'] - .2) > .002)
        sign: float = -1.0 if label.startswith('asm_m1') else 1.0
        row: dict = dict(label=label)
        for column, field, scale in (('p_mw', 'P', sign), ('q_mvar', 'Q', sign), ('voltage_pu', 'Vm', 1.0)):
            actual: np.ndarray = local['Native_asynchronous_machine_' + field]
            reference: np.ndarray = scale * np.interp(local['time_s'], expected['time_s'], expected[column])
            row[column] = dict(max_abs=float(np.max(np.abs(actual[mask] - reference[mask]))), initial=float(actual[0] - reference[0]))
        records.append(row)
        print(label, row['p_mw'], row['q_mvar'], row['voltage_pu'])
    (directory / 'metrics.json').write_text(json.dumps(records, indent=2) + '\n')


if __name__ == '__main__':
    main()
else:
    pass
