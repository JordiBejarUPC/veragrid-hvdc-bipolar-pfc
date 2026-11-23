"""Verify WECC ST2CUT disabled second-input mappings and ownership."""
from pathlib import Path

import numpy as np
import pandas as pd

from VeraGridEngine.Utils.Symbolic.block import Block
import VeraGridEngine.api as gce


def main() -> None:
    """Check each disabled ANDES transducer and the matching fixture block.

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
    linked = linked.merge(machines[['idx', 'gen', 'bus']], left_on='syn', right_on='idx',
                          validate='many_to_one', suffixes=('', '_machine'))
    old: pd.DataFrame = pd.read_csv(root / 'event/ANDES/state_trajectory.csv')
    retry: pd.DataFrame = pd.read_csv(root / 'event/andes_retry_states.csv')
    coverage: pd.DataFrame = pd.read_csv(root / 'event_coupled_meters/state_accounting.csv')
    bindings: pd.DataFrame = pd.read_csv(root / 'event_coupled_meters/other_state_bindings.csv', dtype={'uid': str})
    rows: list[dict[str, str | int | float]] = list()
    for _, setting in linked.iterrows():
        ordinal: int = int(str(setting['idx']).split('_')[-1])
        machine: str = str(setting['syn'])
        generator = grid.generators[int(setting['gen']) - 1]
        assert int(generator.bus.code) == int(setting['bus'])
        block: Block = next(child for child in generator.rms_model.get_all_blocks() if child.name == f"{setting['avr']} ST2CUT")
        assert int(setting['MODE2']) == 0 and float(setting['T2']) == 0.0
        assert all(state.name != 'L2_y' for state in block.state_vars)
        label: str = f'L2_y ST2CUT {ordinal}'
        match: pd.DataFrame = coverage.loc[coverage['andes_variable'] == label]
        assert len(match) == 1 and match.iloc[0]['method'] == 'disabled input zero'
        assert np.max(np.abs(old[label].to_numpy(dtype=float))) == 0.0
        assert np.max(np.abs(retry[label].to_numpy(dtype=float))) == 0.0
        upstream: pd.DataFrame = bindings.loc[bindings['andes_label'] == f'WO_x ST2CUT {ordinal}']
        assert len(upstream) == 1 and int(upstream.iloc[0]['owner_bus']) == int(generator.bus.code)
        rows.append(dict(andes_variable=label, machine=machine, bus=int(generator.bus.code),
                         mode2=int(setting['MODE2']), t2=float(setting['T2']),
                         matched_block=block.name, compiled_washout_uid=str(upstream.iloc[0]['uid']),
                         original_max_abs=0.0, retry_max_abs=0.0))
    assert len(rows) == 25
    pd.DataFrame(rows).to_csv(root / 'event_coupled_meters/disabled_stabilizer_bindings.csv', index=False)


if __name__ == '__main__':
    main()
else:
    pass
