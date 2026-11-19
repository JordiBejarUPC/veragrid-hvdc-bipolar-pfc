"""Check WECC zero-time ST2CUT input mappings against built equations."""
from pathlib import Path

import numpy as np
import pandas as pd

from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.api as gce


def main() -> None:
    """Resolve each input and verify sampled built washout equations.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    grid: gce.MultiCircuit = gce.open_file(str(root / 'wecc179_coupled_meters.veragrid'))
    workbook: Path = root / 'wecc_full.xlsx'
    stabilizers: pd.DataFrame = pd.read_excel(workbook, sheet_name='ST2CUT')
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
    torque_bindings: pd.DataFrame = pd.read_csv(root / 'event_coupled_meters/torque_bindings.csv', dtype={'uid': str})
    coverage: pd.DataFrame = pd.read_csv(root / 'event_coupled_meters/state_accounting.csv')
    selected: pd.DataFrame = coverage.loc[(coverage['method'] == 'derived input signal')
                                           & coverage['andes_variable'].str.contains(' ST2CUT ', regex=False)]
    rows: list[dict[str, str | int | float]] = list()
    for _, entry in selected.iterrows():
        label: str = str(entry['andes_variable'])
        ordinal: int = int(label.rsplit(' ', 1)[1])
        selection: pd.DataFrame = linked.loc[linked['idx'] == f'ST2CUT_{ordinal}']
        assert len(selection) == 1
        setting: pd.Series = selection.iloc[0]
        generator = grid.generators[int(setting['gen']) - 1]
        assert int(generator.bus.code) == int(setting['bus'])
        block: Block = next(child for child in generator.rms_model.get_all_blocks() if child.name == f"{setting['avr']} ST2CUT")
        assert float(setting['T1']) == 0.0 and int(setting['MODE']) in (1, 3)
        assert all(variable.name != 'L1_y' for variable in block.state_vars)
        values: dict[int, float] = dict()
        parameters: dict[str, float] = dict()
        for variable, value in block.event_dict.items():
            assert isinstance(value, Const) and value.value is not None
            values[variable.uid] = float(value.value)
            parameters[variable.name] = float(value.value)
        assert parameters['T1'] == 0.0 and parameters['K1'] == float(setting['K1'])
        assert np.isclose(parameters['power_scale'], float(setting['Sn']) / grid.Sbase, atol=1e-12, rtol=0.0)
        washout: Var = next(variable for variable in block.state_vars if variable.name == 'WO_x')
        equation: Expr = next(eq for variable, eq in zip(block.state_vars, block.state_eqs) if variable.uid == washout.uid)
        washout_binding: pd.DataFrame = bindings.loc[bindings['uid'] == str(washout.uid)]
        assert len(washout_binding) == 1
        signal_name: str = 'omega' if int(setting['MODE']) == 1 else 'Te'
        signal: Var = next(variable for variable in equation.get_vars() if variable.name == signal_name)
        source_outputs: list[Var] = list(variable for child in generator.rms_model.get_all_blocks()
                                         for variable in child.out_vars if variable.uid == signal.uid)
        assert len(source_outputs) >= 1
        if signal_name == 'Te':
            torque_binding: pd.DataFrame = torque_bindings.loc[torque_bindings['uid'] == str(signal.uid)]
            assert len(torque_binding) == 1 and torque_binding.iloc[0]['saved_column'] == f"Te{int(setting['gen'])}"
        else:
            pass
        maximum: float = 0.0
        for sample in (0, 200, 1000, 2000):
            values[washout.uid] = float(states[str(washout_binding.iloc[0]['saved_column'])].iloc[sample])
            if signal_name == 'omega':
                source: pd.DataFrame = bindings.loc[bindings['uid'] == str(signal.uid)]
                assert len(source) == 1
                values[signal.uid] = float(states[str(source.iloc[0]['saved_column'])].iloc[sample])
                expected: float = parameters['K1'] * (values[signal.uid] - 1.0)
            else:
                values[signal.uid] = float(algebraic[f"Te{int(setting['gen'])}"].iloc[sample])
                expected = parameters['K1'] * values[signal.uid] / parameters['power_scale']
            reconstructed: float = values[washout.uid] + parameters['T4'] * float(equation.eval_uid(values))
            maximum = max(maximum, abs(reconstructed - expected))
        assert maximum < 1e-12
        rows.append(dict(andes_variable=label, machine=str(setting['syn']), bus=int(setting['bus']),
                         signal=signal_name, signal_uid=str(signal.uid), washout_uid=str(washout.uid),
                         samples=4, max_symbolic_difference=maximum))
    assert len(rows) == 16
    pd.DataFrame(rows).to_csv(root / 'event_coupled_meters/stabilizer_input_bindings.csv', index=False)


if __name__ == '__main__':
    main()
else:
    pass
