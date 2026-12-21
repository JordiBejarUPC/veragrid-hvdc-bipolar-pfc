"""Verify WECC IEEEST zero-filter input mappings against built equations."""
from pathlib import Path

import numpy as np
import pandas as pd

from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.api as gce


def main() -> None:
    """Check source ownership, base scale and sampled input equations.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    grid: gce.MultiCircuit = gce.open_file(str(root / 'wecc179_coupled_meters.veragrid'))
    workbook: Path = root / 'wecc_full.xlsx'
    stabilizers: pd.DataFrame = pd.read_excel(workbook, sheet_name='IEEEST')
    exciters: pd.DataFrame = pd.concat(list(pd.read_excel(workbook, sheet_name=sheet)[['idx', 'syn']]
                                            for sheet in ('ESST3A', 'EXST1', 'ESDC2A')), ignore_index=True)
    machines: pd.DataFrame = pd.read_excel(workbook, sheet_name='GENROU')
    linked: pd.DataFrame = stabilizers.merge(exciters, left_on='avr', right_on='idx',
                                             validate='many_to_one', suffixes=('', '_exciter'))
    linked = linked.merge(machines[['idx', 'gen', 'bus', 'Sn']], left_on='syn', right_on='idx',
                          validate='many_to_one', suffixes=('', '_machine'))
    states: pd.DataFrame = pd.read_csv(root / 'event_coupled_meters/VeraGrid/state_trajectory.csv')
    algebraic: pd.DataFrame = pd.read_csv(root / 'event_coupled_meters/VeraGrid/algebraic_trajectory.csv',
                                           usecols=['time_s'] + list(f'Te{index}' for index in range(1, 30)))
    bindings: pd.DataFrame = pd.read_csv(root / 'event_coupled_meters/other_state_bindings.csv', dtype={'uid': str})
    torques: pd.DataFrame = pd.read_csv(root / 'event_coupled_meters/torque_bindings.csv', dtype={'uid': str})
    coverage: pd.DataFrame = pd.read_csv(root / 'event_coupled_meters/state_accounting.csv')
    selected: pd.DataFrame = coverage.loc[coverage['method'].isin(('derived input signal', 'derived backward difference'))
                                           & coverage['andes_variable'].str.contains(' IEEEST ', regex=False)]
    rows: list[dict[str, str | int | float]] = list()
    for _, entry in selected.iterrows():
        label: str = str(entry['andes_variable'])
        ordinal: int = int(label.rsplit(' ', 1)[1])
        selection: pd.DataFrame = linked.loc[linked['idx'] == f'IEEEST_{ordinal}']
        assert len(selection) == 1
        setting: pd.Series = selection.iloc[0]
        generator = grid.generators[int(setting['gen']) - 1]
        assert int(generator.bus.code) == int(setting['bus'])
        assert int(setting['MODE']) == 3
        assert all(float(setting[name]) == 0.0 for name in ('A1', 'A2', 'A3', 'A4', 'A5', 'A6', 'T1', 'T2'))
        block: Block = next(child for child in generator.rms_model.get_all_blocks() if child.name == f"{setting['avr']} IEEEST")
        state: Var = next(variable for variable in block.state_vars if variable.name == 'LL2_x')
        equation: Expr = next(eq for variable, eq in zip(block.state_vars, block.state_eqs) if variable.uid == state.uid)
        torque: Var = next(variable for variable in equation.get_vars() if variable.name == 'Te')
        torque_binding: pd.DataFrame = torques.loc[torques['uid'] == str(torque.uid)]
        state_binding: pd.DataFrame = bindings.loc[bindings['uid'] == str(state.uid)]
        assert len(torque_binding) == len(state_binding) == 1
        assert torque_binding.iloc[0]['saved_column'] == f"Te{int(setting['gen'])}"
        values: dict[int, float] = dict()
        parameters: dict[str, float] = dict()
        for variable, value in block.event_dict.items():
            assert isinstance(value, Const) and value.value is not None
            values[variable.uid] = float(value.value)
            parameters[variable.name] = float(value.value)
        assert np.isclose(parameters['SnSb'], float(setting['Sn']) / grid.Sbase, atol=1e-12, rtol=0.0)
        assert np.isclose(parameters['T4'], float(setting['T4']), atol=1e-12, rtol=0.0)
        maximum: float = 0.0
        for sample in (0, 200, 1000, 2000):
            values[state.uid] = float(states[str(state_binding.iloc[0]['saved_column'])].iloc[sample])
            values[torque.uid] = float(algebraic[str(torque_binding.iloc[0]['saved_column'])].iloc[sample])
            recovered: float = values[state.uid] + parameters['T4'] * float(equation.eval_uid(values))
            expected: float = values[torque.uid] / parameters['SnSb']
            maximum = max(maximum, abs(recovered - expected))
        assert maximum < 1e-12
        rows.append(dict(andes_variable=label, machine=str(setting['syn']), bus=int(setting['bus']),
                         torque_uid=str(torque.uid), torque_column=str(torque_binding.iloc[0]['saved_column']),
                         ll2_uid=str(state.uid), samples=4, max_symbolic_difference=maximum,
                         method=str(entry['method'])))
    assert len(rows) == 20
    pd.DataFrame(rows).to_csv(root / 'event_coupled_meters/ieeest_input_bindings.csv', index=False)


if __name__ == '__main__':
    main()
else:
    pass
