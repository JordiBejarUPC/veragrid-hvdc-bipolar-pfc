"""Replay VeraGrid's BusFreq block using saved WECC bus angles."""

from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use('Agg')
from matplotlib import pyplot as plt

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.ieeex1_ieeest_rms_template import _get_bus_frequency_measurement_block
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Replay the actual two symbolic derivatives with backward Euler.

    :return: None.
    """
    directory: Path = Path(__file__).resolve().parent / 'event'
    workbook: Path = Path(__file__).resolve().parent / 'wecc_full.xlsx'
    meters: pd.DataFrame = pd.read_excel(workbook, sheet_name='BusFreq')
    buses: pd.DataFrame = pd.read_excel(workbook, sheet_name='Bus')
    assert np.array_equal(buses['idx'].to_numpy(), buses['uid'].to_numpy() + 1)
    assert len(meters) == 29 and (meters['u'] == 1).all()
    assert (meters['Tf'] == 0.02).all() and (meters['Tw'] == 0.02).all()
    andes: pd.DataFrame = pd.read_csv(directory / 'ANDES/state_trajectory.csv')
    algebraic: pd.DataFrame = pd.read_csv(directory / 'VeraGrid/algebraic_trajectory.csv')
    coverage: pd.DataFrame = pd.read_csv(directory / 'comparison_coverage.csv')
    times: np.ndarray = algebraic.iloc[:, 0].to_numpy()
    assert np.array_equal(times, andes.iloc[:, 0].to_numpy())
    assert np.allclose(np.diff(times), 0.001, rtol=0.0, atol=1e-10)

    # Obtain the linear state matrix from actual VeraGrid symbolic derivatives.
    block: Block = _get_bus_frequency_measurement_block(VarFactory(), 'WECC frequency replay')
    values: dict[int, float] = dict()
    parameter: Var
    expression: Expr
    for parameter, expression in block.event_dict.items():
        values[parameter.uid] = 0.02 if parameter.name in ('Tf', 'Tw') else 0.0
    angle: Var = block.in_vars[0]
    first: Var = block.state_vars[0]
    second: Var = block.state_vars[1]
    values[angle.uid] = 0.0
    values[first.uid] = 0.0
    values[second.uid] = 0.0
    baseline: np.ndarray = np.array([equation.eval_uid(values) for equation in block.state_eqs], dtype=float)
    matrix: np.ndarray = np.empty((2, 2), dtype=float)
    for index, state in enumerate(block.state_vars):
        values[state.uid] = 1.0
        matrix[:, index] = np.array([equation.eval_uid(values) for equation in block.state_eqs]) - baseline
        values[state.uid] = 0.0
    values[angle.uid] = 1.0
    input_gain: np.ndarray = np.array([equation.eval_uid(values) for equation in block.state_eqs]) - baseline
    assert np.allclose(matrix, np.array([[-50.0, 0.0], [50.0, -50.0]]))
    assert np.allclose(input_gain, np.array([50.0, 0.0]))
    backward_euler: np.ndarray = np.linalg.inv(np.eye(2) - 0.001 * matrix)
    results: list[tuple[str, int, float, float]] = list()
    trajectories: dict[str, np.ndarray] = dict(time_s=times)

    # Each bus uses its own initial angle; this is an offline one-way replay.
    for _, meter in meters.iterrows():
        ordinal: int = int(str(meter['idx']).rsplit('_', 1)[1])
        bus: int = int(meter['bus'])
        angle_values: np.ndarray = algebraic[f'Va{bus}'].to_numpy()
        displacement: np.ndarray = angle_values - angle_values[0]
        replay: np.ndarray = np.zeros((len(times), 2), dtype=float)
        for index in range(1, len(times)):
            replay[index] = backward_euler @ (replay[index - 1] + 0.001 * input_gain * displacement[index])
        for state_index, state_name in enumerate(('L_y', 'WO_x')):
            name: str = f'{state_name} BusFreq {ordinal}'
            difference: np.ndarray = replay[:, state_index] - andes[name].to_numpy()
            maximum: float = float(np.max(np.abs(difference)))
            rmse: float = float(np.sqrt(np.mean(difference * difference)))
            results.append((name, bus, maximum, rmse))
            trajectories[name] = replay[:, state_index]
            mask: pd.Series = coverage['andes_variable'] == name
            assert int(mask.sum()) == 1
            assert coverage.loc[mask, 'method'].iloc[0] in ('unaccounted', 'offline meter replay')
            coverage.loc[mask, 'method'] = 'offline meter replay'
            coverage.loc[mask, 'veragrid_source'] = f'VeraGrid meter replay driven by Va{bus}'
            coverage.loc[mask, 'max_abs_error'] = maximum
            coverage.loc[mask, 'rmse'] = rmse
    assert len(results) == 58
    metrics: pd.DataFrame = pd.DataFrame(results, columns=['andes_variable', 'bus', 'max_abs_error', 'rmse'])
    metrics.to_csv(directory / 'frequency_meter_replay_metrics.csv', index=False)
    pd.DataFrame(trajectories).to_csv(directory / 'frequency_meter_replay_trajectory.csv', index=False)
    coverage.to_csv(directory / 'comparison_coverage.csv', index=False)

    # Plot the largest discrepancies while retaining every time series in the CSV.
    figure, axes = plt.subplots(2, 2, figsize=(12, 7))
    largest: pd.DataFrame = metrics.nlargest(4, 'max_abs_error')
    for axis, (_, row) in zip(axes.flat, largest.iterrows()):
        name = str(row['andes_variable'])
        axis.plot(times, trajectories[name] - andes[name].to_numpy())
        axis.set_title(name)
        axis.set_xlabel('Time (s)')
        axis.set_ylabel('VeraGrid replay − ANDES')
        axis.grid(True)
    figure.tight_layout()
    figure.savefig(directory / 'frequency_meter_replay.png', dpi=160)
    plt.close(figure)
    print('Replayed meter quantities:', len(results))
    print('Maximum error:', float(metrics['max_abs_error'].max()))
    print('Unaccounted states:', int((coverage['method'] == 'unaccounted').sum()))


if __name__ == '__main__':
    main()
else:
    pass
