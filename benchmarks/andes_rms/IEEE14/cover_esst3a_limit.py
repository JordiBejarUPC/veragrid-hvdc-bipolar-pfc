"""Account for ANDES states in the resampled IEEE14 ESST3A limit experiment."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.ieeex1_ieeest_rms_template import _get_bus_frequency_measurement_block
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Map direct states, saved algebraics and offline frequency-meter replays.

    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parent
    destination: Path = root / 'event_esst3a_limit'
    andes: pd.DataFrame = pd.read_csv(root / 'event_esst3a_limit/ANDES/state_trajectory.csv')
    grid: pd.DataFrame = pd.read_csv(destination / 'VeraGrid/algebraic_trajectory.csv')
    direct: pd.DataFrame = pd.read_csv(destination / 'per_state_comparison.csv')
    old_meters: pd.DataFrame = pd.read_csv(root / 'event/frequency_meter_replay_metrics.csv')
    workbook: Path = root.parent / 'GENROU_saturation/ieee14_full.xlsx'
    meters: pd.DataFrame = pd.read_excel(workbook, sheet_name='BusFreq')
    assert len(meters) == 3 and np.allclose(meters['Tf'], 0.02) and np.allclose(meters['Tw'], 0.02)
    times: np.ndarray = andes['time_s'].to_numpy(dtype=float)
    assert np.allclose(times, grid['time_s'], rtol=0.0, atol=1e-12)
    assert np.allclose(np.diff(times), 0.001, rtol=0.0, atol=1e-10)
    rows: list[dict[str, str | float]] = list()
    for _, row in direct.iterrows():
        rows.append(dict(andes_variable=str(row['state']), method='coupled state, ANDES interpolated',
                         veragrid_source=str(row['state']), max_abs_error=float(row['max_abs_error_live']),
                         rmse=float(row['rmse_live'])))
    for position, ordinal in enumerate((2, 3, 4, 5), start=1):
        label: str = f'LAW1_y ESST3A {ordinal}'
        source: str = f'LAW1_y{position}'
        difference: np.ndarray = grid[source].to_numpy(dtype=float) - andes[label].to_numpy(dtype=float)
        rows.append(dict(andes_variable=label, method='saved algebraic, ANDES interpolated', veragrid_source=source,
                         max_abs_error=float(np.max(np.abs(difference))),
                         rmse=float(np.sqrt(np.mean(difference * difference)))))
    block: Block = _get_bus_frequency_measurement_block(VarFactory(), 'IEEE14 live frequency replay')
    values: dict[int, float] = dict()
    for parameter, expression in block.event_dict.items():
        values[parameter.uid] = 0.02 if parameter.name in ('Tf', 'Tw') else 0.0
    angle: Var = block.in_vars[0]
    for state in block.state_vars:
        values[state.uid] = 0.0
    values[angle.uid] = 0.0
    baseline: np.ndarray = np.array([equation.eval_uid(values) for equation in block.state_eqs], dtype=float)
    matrix: np.ndarray = np.empty((2, 2))
    for index, state in enumerate(block.state_vars):
        values[state.uid] = 1.0
        matrix[:, index] = np.array([equation.eval_uid(values) for equation in block.state_eqs]) - baseline
        values[state.uid] = 0.0
    values[angle.uid] = 1.0
    input_gain: np.ndarray = np.array([equation.eval_uid(values) for equation in block.state_eqs]) - baseline
    assert np.allclose(matrix, np.array([[-50.0, 0.0], [50.0, -50.0]]))
    assert np.allclose(input_gain, np.array([50.0, 0.0]))
    backward_euler: np.ndarray = np.linalg.inv(np.eye(2) - 0.001 * matrix)
    replay_trajectory: dict[str, np.ndarray] = dict(time_s=times)
    for ordinal in range(1, 4):
        label: str = f'L_y BusFreq {ordinal}'
        matching: pd.DataFrame = old_meters.loc[old_meters['andes_variable'] == label]
        assert len(matching) == 1
        bus: int = int(matching.iloc[0]['bus'])
        physical: pd.DataFrame = meters.loc[meters['idx'] == f'BusFreq_{ordinal}']
        assert len(physical) == 1 and int(physical.iloc[0]['bus']) == bus
        angle_values: np.ndarray = grid[f'Va{bus}'].to_numpy(dtype=float)
        displacement: np.ndarray = angle_values - angle_values[0]
        replay: np.ndarray = np.zeros((len(times), 2))
        for index in range(1, len(times)):
            replay[index] = backward_euler @ (replay[index - 1] + 0.001 * input_gain * displacement[index])
        for index, state_name in enumerate(('L_y', 'WO_x')):
            label = f'{state_name} BusFreq {ordinal}'
            difference = replay[:, index] - andes[label].to_numpy(dtype=float)
            rows.append(dict(andes_variable=label, method='offline meter replay, ANDES interpolated',
                             veragrid_source=f'VeraGrid meter replay driven by Va{bus}',
                             max_abs_error=float(np.max(np.abs(difference))),
                             rmse=float(np.sqrt(np.mean(difference * difference)))))
            replay_trajectory[label] = replay[:, index]
    coverage: pd.DataFrame = pd.DataFrame(rows)
    assert len(coverage) == 66 and not coverage['andes_variable'].duplicated().any()
    assert set(coverage['andes_variable']) == set(andes.columns[1:])
    coverage.to_csv(destination / 'comparison_coverage.csv', index=False)
    pd.DataFrame(replay_trajectory).to_csv(destination / 'frequency_meter_replay_trajectory.csv', index=False)
    figure, axes = plt.subplots(figsize=(9, 4.5))
    for ordinal in range(1, 4):
        label = f'L_y BusFreq {ordinal}'
        axes.plot(times, replay_trajectory[label] - andes[label].to_numpy(dtype=float), label=label)
    axes.set(xlabel='Time (s)', ylabel='Replay − ANDES', title='IEEE14 live-source offline meter replay')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'frequency_meter_replay.png', dpi=160)
    plt.close(figure)
    print('ANDES entries:', len(coverage), 'methods:', coverage['method'].value_counts().to_dict())


if __name__ == '__main__':
    main()
else:
    pass
