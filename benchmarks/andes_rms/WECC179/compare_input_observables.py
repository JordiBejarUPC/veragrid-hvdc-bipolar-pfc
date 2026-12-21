"""Compare coupled WECC input observables against saved ANDES values."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import VeraGridEngine.api as gce


def main() -> None:
    """Compare 37 mapped ANDES entries to 29 coupled algebraic variables.

    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parent
    directory: Path = root / 'event_input_observables'
    grid: gce.MultiCircuit = gce.open_file(str(root / 'wecc179_input_observables.veragrid'))
    old: pd.DataFrame = pd.read_csv(root / 'event_stabilizer_observables/state_accounting.csv')
    selected: pd.DataFrame = old.loc[(old['method'] == 'disabled input zero')
                                     | ((old['method'] == 'derived input signal')
                                        & old['andes_variable'].str.contains(' IEEEST ', regex=False))]
    assert len(selected) == 37
    columns: set[str] = set()
    for label in selected['andes_variable']:
        parts: list[str] = str(label).split()
        name: str = f'obs_ST2_{parts[-1]}_L2_y1' if parts[1] == 'ST2CUT' else f'obs_IEEEST_{parts[-1]}_input1'
        columns.add(name)
    assert len(columns) == 29
    algebraic: pd.DataFrame = pd.read_csv(directory / 'VeraGrid/algebraic_trajectory.csv', usecols=['time_s'] + sorted(columns))
    andes: pd.DataFrame = pd.read_csv(root / 'event/ANDES/state_trajectory.csv',
                                       usecols=['time_s'] + selected['andes_variable'].tolist())
    retry: pd.DataFrame = pd.read_csv(root / 'event/andes_retry_states.csv',
                                       usecols=['time_s'] + selected['andes_variable'].tolist())
    times: np.ndarray = algebraic['time_s'].to_numpy(dtype=float)
    assert np.allclose(times, andes['time_s'], rtol=0.0, atol=1e-12)
    retry_times: np.ndarray = retry['time_s'].to_numpy(dtype=float)
    indices: np.ndarray = np.minimum(np.searchsorted(times, retry_times), len(times) - 1)
    previous: np.ndarray = np.maximum(indices - 1, 0)
    indices = np.where(np.abs(times[previous] - retry_times) < np.abs(times[indices] - retry_times), previous, indices)
    assert np.max(np.abs(times[indices] - retry_times)) < 1e-9
    keep: np.ndarray = ~np.isclose(retry_times, 0.2, atol=1e-10, rtol=0.0)
    assert int(np.sum(~keep)) == 1
    owners: dict[str, tuple[str, int]] = dict()
    for generator in grid.generators:
        for block in generator.rms_model.get_all_blocks():
            for variable in block.algebraic_vars:
                if variable.name.startswith(('obs_ST2_', 'obs_IEEEST_')):
                    owners[variable.name] = (str(variable.uid), int(generator.bus.code))
                else:
                    pass
    rows: list[dict[str, str | int | float]] = list()
    figure, axes = plt.subplots(figsize=(9, 4.5))
    for _, row in selected.iterrows():
        label: str = str(row['andes_variable'])
        parts: list[str] = label.split()
        name: str = f'obs_ST2_{parts[-1]}_L2_y' if parts[1] == 'ST2CUT' else f'obs_IEEEST_{parts[-1]}_input'
        column: str = name + '1'
        samples: np.ndarray = algebraic[column].to_numpy(dtype=float)
        original_difference: np.ndarray = samples - andes[label].to_numpy(dtype=float)
        retry_difference: np.ndarray = samples[indices[keep]] - retry[label].to_numpy(dtype=float)[keep]
        rows.append(dict(andes_variable=label, bus=owners[name][1], veragrid_uid=owners[name][0], veragrid_column=column,
                         original_max_error=float(np.max(np.abs(original_difference))),
                         retry_max_error=float(np.max(np.abs(retry_difference))),
                         retry_rmse=float(np.sqrt(np.mean(retry_difference ** 2))),
                         previous_retry_max_error=float(row['retry_max_error'])))
        axes.plot(times, original_difference, linewidth=0.7)
    assert len(rows) == 37
    axes.set(xlabel='Time (s)', ylabel='VeraGrid − original ANDES', title='WECC179 coupled stabilizer input observables')
    axes.grid(True)
    figure.tight_layout()
    figure.savefig(directory / 'input_observable_errors.png', dpi=160)
    plt.close(figure)
    pd.DataFrame(rows).to_csv(directory / 'input_observable_metrics.csv', index=False)


if __name__ == '__main__':
    main()
else:
    pass
