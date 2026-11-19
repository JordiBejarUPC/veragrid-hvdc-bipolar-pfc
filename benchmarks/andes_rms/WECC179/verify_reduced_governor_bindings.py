"""Verify WECC governor zero-time reductions against the saved fixture."""
from pathlib import Path

import pandas as pd

from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Var
import VeraGridEngine.api as gce


def main() -> None:
    """Check workbook times, saved parameters and upstream compiled states.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    grid: gce.MultiCircuit = gce.open_file(str(root / 'wecc179_coupled_meters.veragrid'))
    governors: pd.DataFrame = pd.read_excel(root / 'wecc_full.xlsx', sheet_name='IEEEG1')
    machines: pd.DataFrame = pd.read_excel(root / 'wecc_full.xlsx', sheet_name='GENROU')
    bindings: pd.DataFrame = pd.read_csv(root / 'event_coupled_meters/other_state_bindings.csv', dtype={'uid': str})
    coverage: pd.DataFrame = pd.read_csv(root / 'event_coupled_meters/state_accounting.csv')
    reduced: pd.DataFrame = coverage.loc[coverage['method'] == 'reduced coupled state']
    rows: list[dict[str, str | int | float]] = list()
    for _, governor in governors.iterrows():
        ordinal: int = int(str(governor['idx']).split('_')[-1])
        machine: str = str(governor['syn'])
        matched: pd.DataFrame = machines.loc[machines['idx'] == machine]
        assert len(matched) == 1
        generator_index: int = int(matched.iloc[0]['gen']) - 1
        generator = grid.generators[generator_index]
        assert int(generator.bus.code) == int(matched.iloc[0]['bus'])
        block: Block = next(child for child in generator.rms_model.get_all_blocks() if child.name == f'{machine} IEEEG1')
        settings: dict[str, float] = dict()
        for variable, value in block.event_dict.items():
            if variable.name in ('T5', 'T6', 'T7'):
                assert isinstance(value, Const) and value.value is not None
                settings[variable.name] = float(value.value)
            else:
                pass
        assert settings['T5'] == float(governor['T5']) == 0.0
        assert settings['T6'] == float(governor['T6']) == 0.0
        assert settings['T7'] == float(governor['T7'])
        l4: Var = next(state for state in block.state_vars if state.name == 'L4_y')
        source: str = f'L4_y IEEEG1 {ordinal}'
        binding: pd.DataFrame = bindings.loc[bindings['andes_label'] == source]
        assert len(binding) == 1 and str(binding.iloc[0]['uid']) == str(l4.uid)
        has_l7: bool = any(state.name == 'L7_y' for state in block.state_vars)
        assert has_l7 == (settings['T7'] > 0.0)
        stages: tuple[str, ...] = ('L5_y', 'L6_y', 'L7_y') if settings['T7'] == 0.0 else ('L5_y', 'L6_y')
        for stage in stages:
            label: str = f'{stage} IEEEG1 {ordinal}'
            comparison: pd.DataFrame = reduced.loc[reduced['andes_variable'] == label]
            assert len(comparison) == 1 and comparison.iloc[0]['veragrid_source'] == source
            rows.append(dict(andes_variable=label, machine=machine, bus=int(generator.bus.code),
                             source_state=source, source_uid=str(l4.uid), saved_column=str(binding.iloc[0]['saved_column']),
                             t5=settings['T5'], t6=settings['T6'], t7=settings['T7']))
    assert len(rows) == len(reduced) == 59
    pd.DataFrame(rows).to_csv(root / 'event_coupled_meters/reduced_governor_bindings.csv', index=False)


if __name__ == '__main__':
    main()
else:
    pass
