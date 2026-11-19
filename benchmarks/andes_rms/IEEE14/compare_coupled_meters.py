"""Compare coupled IEEE14 frequency-meter states with ANDES and offline replay."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import VeraGridEngine.api as gce


def main() -> None:
    """Check saved fixture attachment and compare all six meter states.

    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parent
    directory: Path = root / 'event_coupled_meters'
    grid: gce.MultiCircuit = gce.open_file(str(root / 'ieee14_coupled_meters.veragrid'))
    # BusFreq ordinals in the archived ANDES workbook correspond to buses 3, 1, 2.
    andes_ordinals: tuple[int, int, int] = (2, 3, 1)
    for bus_index in range(3):
        meter_names: list[str] = list(child.name for child in grid.buses[bus_index].rms_model.children)
        assert f'BusFreq_{bus_index + 1}' in meter_names
    andes: pd.DataFrame = pd.read_csv(root / 'event/ANDES/state_trajectory.csv')
    replay: pd.DataFrame = pd.read_csv(root / 'event/frequency_meter_replay_trajectory.csv')
    baseline: pd.DataFrame = pd.read_csv(root / 'event/VeraGrid/state_trajectory.csv')
    veragrid: pd.DataFrame = pd.read_csv(directory / 'VeraGrid/state_trajectory.csv')
    algebraic: pd.DataFrame = pd.read_csv(directory / 'VeraGrid/algebraic_trajectory.csv')
    times: np.ndarray = andes['time_s'].to_numpy(dtype=float)
    assert np.allclose(times, veragrid['time_s'], atol=1e-12, rtol=0.0)
    assert np.allclose(times, replay['time_s'], atol=1e-12, rtol=0.0)
    rows: list[dict[str, str | int | float]] = list()
    coverage: list[dict[str, str | float]] = list()
    # Existing machine/controller states follow the six newly attached bus states.
    assert baseline.shape[1] == 57 and veragrid.shape[1] == 63
    old_names: list[str] = list(baseline.columns[1:])
    new_names: list[str] = list(veragrid.columns[7:])
    assert set(old_names).issubset(set(andes.columns))
    assert np.allclose(baseline.iloc[:, 1:].to_numpy(dtype=float), veragrid.iloc[:, 7:].to_numpy(dtype=float),
                       atol=1e-10, rtol=0.0)
    angle_offsets: list[float] = list(float(veragrid[new_names[index]].iloc[0] - andes[name].iloc[0])
                                      for index, name in enumerate(old_names) if name.startswith('delta GENROU '))
    angle_offset: float = float(np.median(np.array(angle_offsets)))
    for index, name in enumerate(old_names):
        offset: float = angle_offset if name.startswith('delta GENROU ') else 0.0
        difference: np.ndarray = veragrid[new_names[index]].to_numpy(dtype=float) - offset - andes[name].to_numpy(dtype=float)
        coverage.append(dict(andes_variable=name, method='coupled state', veragrid_source=new_names[index],
                             max_abs_error=float(np.max(np.abs(difference))),
                             rmse=float(np.sqrt(np.mean(difference ** 2)))))
    figure, axes = plt.subplots(2, 1, figsize=(8, 7), sharex=True)
    for bus_index in range(3):
        ordinal: int = andes_ordinals[bus_index]
        for state_index, state_name in enumerate(('L_y', 'WO_x')):
            andes_name: str = f'{state_name} BusFreq {ordinal}'
            veragrid_name: str = f'{state_name}{bus_index + 1}'
            difference: np.ndarray = veragrid[veragrid_name].to_numpy(dtype=float) - andes[andes_name].to_numpy(dtype=float)
            replay_difference: np.ndarray = veragrid[veragrid_name].to_numpy(dtype=float) - replay[andes_name].to_numpy(dtype=float)
            rows.append(dict(andes_variable=andes_name, bus=bus_index + 1, veragrid_state=veragrid_name,
                             max_abs_error=float(np.max(np.abs(difference))),
                             rmse=float(np.sqrt(np.mean(difference ** 2))),
                             max_abs_difference_from_replay=float(np.max(np.abs(replay_difference)))))
            coverage.append(dict(andes_variable=andes_name, method='coupled state', veragrid_source=veragrid_name,
                                 max_abs_error=float(np.max(np.abs(difference))),
                                 rmse=float(np.sqrt(np.mean(difference ** 2)))))
            axes[state_index].plot(times, difference, label=f'Bus {bus_index + 1}')
    for index, ordinal in enumerate((2, 3, 4, 5), start=1):
        andes_name: str = f'LAW1_y ESST3A {ordinal}'
        source: str = f'LAW1_y{index}'
        difference: np.ndarray = algebraic[source].to_numpy(dtype=float) - andes[andes_name].to_numpy(dtype=float)
        coverage.append(dict(andes_variable=andes_name, method='coupled algebraic', veragrid_source=source,
                             max_abs_error=float(np.max(np.abs(difference))),
                             rmse=float(np.sqrt(np.mean(difference ** 2)))))
    coverage_frame: pd.DataFrame = pd.DataFrame(coverage)
    assert len(coverage_frame) == 66 and not coverage_frame['andes_variable'].duplicated().any()
    assert set(coverage_frame['andes_variable']) == set(andes.columns[1:])
    coverage_frame.to_csv(directory / 'state_accounting.csv', index=False)
    for index, state_name in enumerate(('L_y', 'WO_x')):
        axes[index].set(ylabel=f'{state_name} error', title=f'Coupled frequency meter: {state_name}')
        axes[index].grid(True)
        axes[index].legend()
    axes[1].set_xlabel('Time (s)')
    figure.tight_layout()
    figure.savefig(directory / 'coupled_meter_errors.png', dpi=160)
    plt.close(figure)
    pd.DataFrame(rows).to_csv(directory / 'coupled_meter_metrics.csv', index=False)


if __name__ == '__main__':
    main()
else:
    pass
