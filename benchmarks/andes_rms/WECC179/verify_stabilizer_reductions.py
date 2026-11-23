"""Check WECC ST2CUT reduced lead-lag signals against built equations."""
from pathlib import Path

import numpy as np
import pandas as pd

from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var
import VeraGridEngine.api as gce


def main() -> None:
    """Validate bypass settings, sources and sampled symbolic reconstruction.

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
    columns: list[str] = ['time_s'] + list(f'Te{index}' for index in range(1, 30))
    algebraic: pd.DataFrame = pd.read_csv(root / 'event_coupled_meters/VeraGrid/algebraic_trajectory.csv', usecols=columns)
    bindings: pd.DataFrame = pd.read_csv(root / 'event_coupled_meters/other_state_bindings.csv', dtype={'uid': str})
    coverage: pd.DataFrame = pd.read_csv(root / 'event_coupled_meters/state_accounting.csv')
    reduced: pd.DataFrame = coverage.loc[coverage['method'] == 'derived lead-lag signal']
    rows: list[dict[str, str | int | float]] = list()
    for _, entry in reduced.iterrows():
        label: str = str(entry['andes_variable'])
        stage: str = label.split()[0]
        ordinal: int = int(label.rsplit(' ', 1)[1])
        selection: pd.DataFrame = linked.loc[linked['idx'] == f'ST2CUT_{ordinal}']
        assert len(selection) == 1
        setting: pd.Series = selection.iloc[0]
        generator = grid.generators[int(setting['gen']) - 1]
        assert int(generator.bus.code) == int(setting['bus'])
        block: Block = next(child for child in generator.rms_model.get_all_blocks() if child.name == f"{setting['avr']} ST2CUT")
        parameters: dict[str, float] = dict()
        values: dict[int, float] = dict()
        for variable, value in block.event_dict.items():
            assert isinstance(value, Const) and value.value is not None
            values[variable.uid] = float(value.value)
            parameters[variable.name] = float(value.value)
        for name in ('T5', 'T6', 'T7', 'T8', 'T9', 'T10'):
            assert np.isclose(parameters[name], float(setting[name]), atol=1e-12, rtol=0.0)
        if stage == 'LL2_x':
            assert parameters['T7'] == parameters['T8'] == 0.0
            assert all(variable.name != 'LL2_x' for variable in block.state_vars)
        else:
            assert parameters['T9'] == parameters['T10'] == 0.0
            assert all(variable.name != 'LL3_x' for variable in block.state_vars)
        state_by_name: dict[str, Var] = dict((variable.name, variable) for variable in block.state_vars)
        state_column: dict[str, str] = dict()
        for name, variable in state_by_name.items():
            matched: pd.DataFrame = bindings.loc[bindings['uid'] == str(variable.uid)]
            assert len(matched) == 1
            state_column[name] = str(matched.iloc[0]['saved_column'])
        first_eq: Expr = next(eq for variable, eq in zip(block.state_vars, block.state_eqs) if variable.name == 'LL1_x')
        max_difference: float = 0.0
        for sample in (0, 200, 1000, 2000):
            for name, variable in state_by_name.items():
                values[variable.uid] = float(states[state_column[name]].iloc[sample])
            for variable in first_eq.get_vars():
                if variable.name == 'omega':
                    matched = bindings.loc[bindings['andes_label'] == f"omega GENROU {int(setting['gen'])}"]
                    assert len(matched) == 1
                    values[variable.uid] = float(states[str(matched.iloc[0]['saved_column'])].iloc[sample])
                elif variable.name == 'Te':
                    values[variable.uid] = float(algebraic[f"Te{int(setting['gen'])}"].iloc[sample])
                else:
                    pass
            first_output: float = values[state_by_name['LL1_x'].uid] + parameters['T5'] * float(first_eq.eval_uid(values))
            if stage == 'LL3_x' and parameters['T8'] > 0.0:
                second_eq: Expr = next(eq for variable, eq in zip(block.state_vars, block.state_eqs) if variable.name == 'LL2_x')
                output: float = values[state_by_name['LL2_x'].uid] + parameters['T7'] * float(second_eq.eval_uid(values))
            else:
                output = first_output
            if setting['T1'] > 0:
                first_input: float = values[state_by_name['L1_y'].uid]
            elif int(setting['MODE']) == 1:
                first_input = parameters['K1'] * (values[next(variable.uid for variable in first_eq.get_vars() if variable.name == 'omega')] - 1.0)
            else:
                assert int(setting['MODE']) == 3
                first_input = parameters['K1'] * float(algebraic[f"Te{int(setting['gen'])}"].iloc[sample]) / parameters['power_scale']
            wash: float = parameters['T3'] / parameters['T4'] * (first_input - values[state_by_name['WO_x'].uid])
            reference: float = values[state_by_name['LL1_x'].uid] + parameters['T5'] / parameters['T6'] * (wash - values[state_by_name['LL1_x'].uid])
            if stage == 'LL3_x' and parameters['T8'] > 0.0:
                reference = values[state_by_name['LL2_x'].uid] + parameters['T7'] / parameters['T8'] * (reference - values[state_by_name['LL2_x'].uid])
            else:
                pass
            max_difference = max(max_difference, abs(output - reference))
        assert max_difference < 1e-12
        rows.append(dict(andes_variable=label, machine=str(setting['syn']), bus=int(setting['bus']),
                         source_block=block.name, ll1_uid=str(state_by_name['LL1_x'].uid),
                         samples=4, max_symbolic_difference=max_difference))
    assert len(rows) == 19
    pd.DataFrame(rows).to_csv(root / 'event_coupled_meters/stabilizer_reduction_bindings.csv', index=False)


if __name__ == '__main__':
    main()
else:
    pass
