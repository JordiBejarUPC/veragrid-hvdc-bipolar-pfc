"""Compare coupled IEEE39 frequency-meter states to ANDES and offline replay."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import VeraGridEngine.api as gce


def main() -> None:
    """Check bus associations and compare all 20 meter states.

    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parent
    directory: Path = root / 'base_coupled_meters'
    grid: gce.MultiCircuit = gce.open_file(str(root / 'ieee39_coupled_meters.veragrid'))
    meters: pd.DataFrame = pd.read_excel(root / 'ieee39_full.xlsx', sheet_name='BusFreq')
    andes: pd.DataFrame = pd.read_csv(root / 'base/ANDES/state_trajectory.csv')
    replay: pd.DataFrame = pd.read_csv(root / 'base/frequency_meter_replay_trajectory.csv')
    baseline: pd.DataFrame = pd.read_csv(root / 'base/VeraGrid/state_trajectory.csv')
    veragrid: pd.DataFrame = pd.read_csv(directory / 'VeraGrid/state_trajectory.csv')
    algebraic: pd.DataFrame = pd.read_csv(directory / 'VeraGrid/algebraic_trajectory.csv')
    times: np.ndarray = andes['time_s'].to_numpy(dtype=float)
    assert np.allclose(times, veragrid['time_s'], atol=1e-12, rtol=0.0)
    assert np.allclose(times, replay['time_s'], atol=1e-12, rtol=0.0)
    assert baseline.shape[1] == 131 and veragrid.shape[1] == 151
    assert np.allclose(baseline.iloc[:, 1:].to_numpy(dtype=float), veragrid.iloc[:, 21:].to_numpy(dtype=float),
                       atol=1e-10, rtol=0.0)
    rows: list[dict[str, str | int | float]] = list()
    coverage: list[dict[str, str | float]] = list()
    figure, axes = plt.subplots(2, 1, figsize=(8, 7), sharex=True)
    for index, row in meters.iterrows():
        bus: int = int(row['bus'])
        assert any(child.name == f'BusFreq_{bus}' for child in grid.buses[bus - 1].rms_model.children)
        ordinal: int = int(str(row['idx']).split('_')[-1])
        for state_index, state in enumerate(('L_y', 'WO_x')):
            andes_name: str = f'{state} BusFreq {ordinal}'
            veragrid_name: str = f'{state}{index + 1}'
            difference: np.ndarray = veragrid[veragrid_name].to_numpy(dtype=float) - andes[andes_name].to_numpy(dtype=float)
            replay_difference: np.ndarray = veragrid[veragrid_name].to_numpy(dtype=float) - replay[andes_name].to_numpy(dtype=float)
            rows.append(dict(andes_variable=andes_name, bus=bus, veragrid_state=veragrid_name,
                             max_abs_error=float(np.max(np.abs(difference))),
                             rmse=float(np.sqrt(np.mean(difference ** 2))),
                             max_abs_difference_from_replay=float(np.max(np.abs(replay_difference)))))
            coverage.append(dict(andes_variable=andes_name, method='coupled state', veragrid_source=veragrid_name,
                                 max_abs_error=float(np.max(np.abs(difference))), rmse=float(np.sqrt(np.mean(difference ** 2)))))
            axes[state_index].plot(times, difference, label=f'Bus {bus}')
    assert len(rows) == 20
    # Recompute all other metrics from this run under the earlier explicit mappings.
    direct: pd.DataFrame = pd.read_csv(root / 'base/direct_state_sources.csv')
    old_positions: dict[str, int] = dict((name, index) for index, name in enumerate(baseline.columns[1:]))
    offsets: list[float] = list(float(veragrid.iloc[0, old_positions[str(row['veragrid_column'])] + 21]
                                      - andes[str(row['andes_variable'])].iloc[0])
                                for _, row in direct.iterrows() if str(row['andes_variable']).startswith('delta '))
    angle_offset: float = float(np.median(np.array(offsets)))
    for _, row in direct.iterrows():
        label: str = str(row['andes_variable'])
        position: int = old_positions[str(row['veragrid_column'])] + 21
        samples: np.ndarray = veragrid.iloc[:, position].to_numpy(dtype=float)
        if label.startswith('delta '):
            samples = samples - angle_offset
        else:
            pass
        difference: np.ndarray = samples - andes[label].to_numpy(dtype=float)
        coverage.append(dict(andes_variable=label, method='coupled state', veragrid_source=str(veragrid.columns[position]),
                             max_abs_error=float(np.max(np.abs(difference))), rmse=float(np.sqrt(np.mean(difference ** 2)))))
    old_coverage: pd.DataFrame = pd.read_csv(root / 'base/comparison_coverage.csv')
    for _, row in old_coverage.iterrows():
        method: str = str(row['method'])
        if method in ('saved algebraic', 'derived backward difference'):
            label: str = str(row['andes_variable'])
            source: str = str(row['veragrid_source'])
            samples: np.ndarray = algebraic[source].to_numpy(dtype=float)
            if ' IEEEST ' in label:
                generator_index: int = int(label.rsplit(' ', 1)[1]) - 1
                samples = samples / (grid.generators[generator_index].Snom / grid.Sbase)
            else:
                pass
            if method == 'derived backward difference':
                samples = np.diff(samples) / np.diff(times)
                reference: np.ndarray = andes[label].to_numpy(dtype=float)[1:]
            else:
                reference = andes[label].to_numpy(dtype=float)
            difference = samples - reference
            coverage.append(dict(andes_variable=label, method=method, veragrid_source=source,
                                 source_transform=str(row['source_transform']) if pd.notna(row['source_transform']) else '',
                                 max_abs_error=float(np.max(np.abs(difference))), rmse=float(np.sqrt(np.mean(difference ** 2)))))
        else:
            pass
    coverage_frame: pd.DataFrame = pd.DataFrame(coverage)
    assert len(coverage_frame) == 220 and not coverage_frame['andes_variable'].duplicated().any()
    assert set(coverage_frame['andes_variable']) == set(andes.columns[1:])
    coverage_frame.to_csv(directory / 'state_accounting.csv', index=False)
    for index, state in enumerate(('L_y', 'WO_x')):
        axes[index].set(ylabel=f'{state} error', title=f'Coupled frequency meter: {state}')
        axes[index].grid(True)
        axes[index].legend(ncol=2, fontsize=8)
    axes[1].set_xlabel('Time (s)')
    figure.tight_layout()
    figure.savefig(directory / 'coupled_meter_errors.png', dpi=160)
    plt.close(figure)
    pd.DataFrame(rows).to_csv(directory / 'coupled_meter_metrics.csv', index=False)


if __name__ == '__main__':
    main()
else:
    pass
