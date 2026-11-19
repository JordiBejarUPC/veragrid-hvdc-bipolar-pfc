"""Compare coupled ST2CUT observables with ANDES reduced-state values."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import VeraGridEngine.api as gce


def main() -> None:
    """Compare all 35 observed signals against both saved ANDES runs.

    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parent
    directory: Path = root / 'event_stabilizer_observables'
    grid: gce.MultiCircuit = gce.open_file(str(root / 'wecc179_stabilizer_observables.veragrid'))
    workbook: Path = root / 'wecc_full.xlsx'
    stabilizers: pd.DataFrame = pd.read_excel(workbook, sheet_name='ST2CUT')
    exciters: pd.DataFrame = pd.concat(list(pd.read_excel(workbook, sheet_name=sheet)[['idx', 'syn']]
                                            for sheet in ('ESST3A', 'EXST1', 'ESDC2A')), ignore_index=True)
    machines: pd.DataFrame = pd.read_excel(workbook, sheet_name='GENROU')
    linked: pd.DataFrame = stabilizers.merge(exciters, left_on='avr', right_on='idx',
                                             validate='many_to_one', suffixes=('', '_exciter'))
    linked = linked.merge(machines[['idx', 'gen', 'bus']], left_on='syn', right_on='idx',
                          validate='many_to_one', suffixes=('', '_machine'))
    old: pd.DataFrame = pd.read_csv(root / 'event_coupled_meters/state_accounting.csv')
    selected: pd.DataFrame = old.loc[(old['method'] == 'derived lead-lag signal')
                                      | ((old['method'] == 'derived input signal')
                                         & old['andes_variable'].str.contains(' ST2CUT ', regex=False))]
    assert len(selected) == 35
    columns: list[str] = list()
    for label in selected['andes_variable']:
        parts: list[str] = str(label).split()
        columns.append(f'obs_ST2_{parts[-1]}_{parts[0]}1')
    algebraic: pd.DataFrame = pd.read_csv(directory / 'VeraGrid/algebraic_trajectory.csv', usecols=['time_s'] + columns)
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
    rows: list[dict[str, str | int | float]] = list()
    figure, axes = plt.subplots(figsize=(9, 4.5))
    for _, row in selected.iterrows():
        label: str = str(row['andes_variable'])
        parts: list[str] = label.split()
        name: str = f'obs_ST2_{parts[-1]}_{parts[0]}'
        column: str = name + '1'
        setting: pd.DataFrame = linked.loc[linked['idx'] == f'ST2CUT_{parts[-1]}']
        assert len(setting) == 1
        generator = grid.generators[int(setting.iloc[0]['gen']) - 1]
        block = next(child for child in generator.rms_model.get_all_blocks() if child.name == f"{setting.iloc[0]['avr']} ST2CUT")
        variable = next(item for item in block.algebraic_vars if item.name == name)
        samples: np.ndarray = algebraic[column].to_numpy(dtype=float)
        original_difference: np.ndarray = samples - andes[label].to_numpy(dtype=float)
        retry_difference: np.ndarray = samples[indices[keep]] - retry[label].to_numpy(dtype=float)[keep]
        rows.append(dict(andes_variable=label, bus=int(setting.iloc[0]['bus']), veragrid_uid=str(variable.uid),
                         veragrid_column=column, original_max_error=float(np.max(np.abs(original_difference))),
                         retry_max_error=float(np.max(np.abs(retry_difference))),
                         retry_rmse=float(np.sqrt(np.mean(retry_difference ** 2))),
                         previous_retry_max_error=float(row['retry_max_error'])))
        axes.plot(times, original_difference, linewidth=0.7)
    axes.set(xlabel='Time (s)', ylabel='VeraGrid − original ANDES', title='WECC179 coupled ST2CUT observables')
    axes.grid(True)
    figure.tight_layout()
    figure.savefig(directory / 'stabilizer_observable_errors.png', dpi=160)
    plt.close(figure)
    pd.DataFrame(rows).to_csv(directory / 'stabilizer_observable_metrics.csv', index=False)


if __name__ == '__main__':
    main()
else:
    pass
