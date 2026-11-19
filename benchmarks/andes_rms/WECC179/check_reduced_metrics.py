"""Recompute WECC reduced governor and selected stabilizer input metrics."""
from pathlib import Path
import re

import numpy as np
import pandas as pd


def main() -> None:
    """Compare saved mapped signals with ANDES and their ledger metrics.

    :return: None.
    """
    directory: Path = Path(__file__).resolve().parent / 'event'
    ledger: pd.DataFrame = pd.read_csv(directory / 'comparison_coverage.csv')
    andes: pd.DataFrame = pd.read_csv(directory / 'ANDES/state_trajectory.csv')
    states: pd.DataFrame = pd.read_csv(directory / 'VeraGrid/state_trajectory.csv')
    algebraic: pd.DataFrame = pd.read_csv(directory / 'VeraGrid/algebraic_trajectory.csv')
    assert np.allclose(andes['time_s'], states['time_s'], atol=1e-12, rtol=0.0)
    assert np.allclose(andes['time_s'], algebraic['time_s'], atol=1e-12, rtol=0.0)
    selected: pd.DataFrame = ledger.loc[
        ledger['method'].isin(('reduced coupled state', 'disabled input zero'))
        | ((ledger['method'] == 'derived input signal')
           & ledger['andes_variable'].str.contains(' ST2CUT ', regex=False))
    ]
    rows: list[dict[str, str | float]] = list()
    for _, row in selected.iterrows():
        label: str = str(row['andes_variable'])
        source: str = str(row['veragrid_source'])
        if row['method'] == 'reduced coupled state':
            samples: np.ndarray = states[source].to_numpy(dtype=float)
        elif row['method'] == 'disabled input zero':
            samples = np.zeros(len(andes))
        else:
            speed_match: re.Match[str] | None = re.fullmatch(r'([-\d.]+) \* \((omega GENROU \d+) - 1\)', source)
            power_match: re.Match[str] | None = re.fullmatch(r'([-\d.]+) \* (Te\d+) \* ([\d.]+) / ([\d.]+)', source)
            if speed_match is not None:
                samples = float(speed_match.group(1)) * (states[speed_match.group(2)].to_numpy(dtype=float) - 1.0)
            else:
                assert power_match is not None
                samples = (float(power_match.group(1)) * algebraic[power_match.group(2)].to_numpy(dtype=float)
                           * float(power_match.group(3)) / float(power_match.group(4)))
        difference: np.ndarray = samples - andes[label].to_numpy(dtype=float)
        maximum: float = float(np.max(np.abs(difference)))
        rmse: float = float(np.sqrt(np.mean(difference * difference)))
        rows.append(dict(andes_variable=label, method=str(row['method']), source=source,
                         recomputed_max_abs_error=maximum, recorded_max_abs_error=float(row['max_abs_error']),
                         recomputed_rmse=rmse, recorded_rmse=float(row['rmse'])))
    workbook: Path = directory.parent / 'wecc_full.xlsx'
    stabilizers: pd.DataFrame = pd.read_excel(workbook, sheet_name='ST2CUT')
    exciters: pd.DataFrame = pd.concat(list(pd.read_excel(workbook, sheet_name=sheet)[['idx', 'syn']]
                                            for sheet in ('ESST3A', 'EXST1', 'ESDC2A')), ignore_index=True)
    generators: pd.DataFrame = pd.read_excel(workbook, sheet_name='GENROU')
    linked: pd.DataFrame = stabilizers.merge(exciters, left_on='avr', right_on='idx',
                                              validate='many_to_one', suffixes=('', '_exciter'))
    linked = linked.merge(generators[['idx', 'gen', 'Sn']], left_on='syn', right_on='idx',
                          validate='many_to_one', suffixes=('', '_generator'))
    selected_lead: pd.DataFrame = ledger.loc[ledger['method'] == 'derived lead-lag signal']
    assert len(selected_lead) == 19
    for _, entry in selected_lead.iterrows():
        label = str(entry['andes_variable'])
        stage: str = label.split(' ')[0]
        ordinal: int = int(label.rsplit(' ', 1)[1])
        matching: pd.DataFrame = linked.loc[linked['idx'].astype(str) == f'ST2CUT_{ordinal}']
        assert len(matching) == 1
        setting: pd.Series = matching.iloc[0]
        generator: int = int(setting['gen'])
        if setting['T1'] > 0:
            first: np.ndarray = states[f'L1_y ST2CUT {ordinal}'].to_numpy(dtype=float)
        elif setting['MODE'] == 1:
            first = float(setting['K1']) * (states[f'omega GENROU {generator}'].to_numpy(dtype=float) - 1.0)
        else:
            assert setting['MODE'] == 3
            first = float(setting['K1']) * algebraic[f'Te{generator}'].to_numpy(dtype=float) * 100.0 / float(setting['Sn'])
        wash: np.ndarray = float(setting['T3']) / float(setting['T4']) * (
            first - states[f'WO_x ST2CUT {ordinal}'].to_numpy(dtype=float))
        memory: np.ndarray = states[f'LL1_x ST2CUT {ordinal}'].to_numpy(dtype=float)
        first_lead: np.ndarray = memory + float(setting['T5']) / float(setting['T6']) * (wash - memory)
        if stage == 'LL2_x' or setting['T8'] == 0:
            samples = first_lead
        else:
            memory = states[f'LL2_x ST2CUT {ordinal}'].to_numpy(dtype=float)
            samples = memory + float(setting['T7']) / float(setting['T8']) * (first_lead - memory)
        difference = samples - andes[label].to_numpy(dtype=float)
        rows.append(dict(andes_variable=label, method=str(entry['method']), source=str(entry['veragrid_source']),
                         recomputed_max_abs_error=float(np.max(np.abs(difference))),
                         recorded_max_abs_error=float(entry['max_abs_error']),
                         recomputed_rmse=float(np.sqrt(np.mean(difference * difference))),
                         recorded_rmse=float(entry['rmse'])))
    result: pd.DataFrame = pd.DataFrame(rows)
    assert len(result) == 119
    max_difference: float = float(np.max(np.abs(result['recomputed_max_abs_error'] - result['recorded_max_abs_error'])))
    rmse_difference: float = float(np.max(np.abs(result['recomputed_rmse'] - result['recorded_rmse'])))
    assert max_difference < 1e-12 and rmse_difference < 1e-12
    result.to_csv(directory / 'reduced_metrics_recomputed.csv', index=False)
    print('Entries:', len(result), 'maximum discrepancy:', max_difference, 'RMSE discrepancy:', rmse_difference)


if __name__ == '__main__':
    main()
else:
    pass
