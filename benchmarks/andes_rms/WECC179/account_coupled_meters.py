"""Recompute all WECC179 state mappings for the coupled-meter event."""
from pathlib import Path
import re

import numpy as np
import pandas as pd


def main(destination: Path, use_observables: bool, use_inputs: bool) -> None:
    """Compare every saved ANDES state to coupled or derived signals.

    :param destination: Saved VeraGrid event scenario directory.
    :param use_observables: Compare the 35 ST2CUT algebraic observables when present.
    :param use_inputs: Compare the 29 added IEEEST and disabled-input observables.
    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    ledger: pd.DataFrame = pd.read_csv(root / 'event/comparison_coverage.csv')
    andes: pd.DataFrame = pd.read_csv(root / 'event/ANDES/state_trajectory.csv')
    retry: pd.DataFrame = pd.read_csv(root / 'event/andes_retry_states.csv')
    baseline_header: pd.DataFrame = pd.read_csv(root / 'event/VeraGrid/state_trajectory.csv', nrows=0)
    new_states: pd.DataFrame = pd.read_csv(destination / 'VeraGrid/state_trajectory.csv')
    old_names: list[str] = list(baseline_header.columns[1:])
    states: pd.DataFrame = new_states.iloc[:, 59:].copy()
    states.columns = old_names
    meter_bindings: pd.DataFrame = pd.read_csv(root / 'event_coupled_meters/coupled_meter_metrics.csv')
    meter_columns: dict[str, str] = dict(zip(meter_bindings['andes_variable'], meter_bindings['veragrid_state']))
    if use_observables:
        observed: pd.DataFrame = pd.read_csv(root / 'event_stabilizer_observables/stabilizer_observable_metrics.csv')
        observable_columns: dict[str, str] = dict(zip(observed['andes_variable'], observed['veragrid_column']))
        assert len(observable_columns) == 35
    else:
        observable_columns = dict()
    if use_inputs:
        inputs: pd.DataFrame = pd.read_csv(destination / 'input_observable_metrics.csv')
        assert len(inputs) == 37
        for _, row in inputs.iterrows():
            observable_columns[str(row['andes_variable'])] = str(row['veragrid_column'])
        assert len(observable_columns) == 72
    else:
        pass
    required_algebraics: set[str] = set()
    for _, row in ledger.iterrows():
        source: str = str(row['veragrid_source'])
        for match in re.findall(r'\b(?:Te\d+|LAW1_y\d+)\b', source):
            required_algebraics.add(match)
    for column in observable_columns.values():
        required_algebraics.add(column)
    # ST2 lead-lag reconstructions use generator torque even when the ledger names only a filter stage.
    algebraic_header: pd.DataFrame = pd.read_csv(destination / 'VeraGrid/algebraic_trajectory.csv', nrows=0)
    for name in algebraic_header.columns:
        if re.fullmatch(r'Te\d+', name) is not None:
            required_algebraics.add(name)
        else:
            pass
    algebraic: pd.DataFrame = pd.read_csv(destination / 'VeraGrid/algebraic_trajectory.csv',
                                           usecols=['time_s'] + sorted(required_algebraics))
    times: np.ndarray = new_states['time_s'].to_numpy(dtype=float)
    retry_times: np.ndarray = retry['time_s'].to_numpy(dtype=float)
    indices: np.ndarray = np.minimum(np.searchsorted(times, retry_times), len(times) - 1)
    previous: np.ndarray = np.maximum(indices - 1, 0)
    indices = np.where(np.abs(times[previous] - retry_times) < np.abs(times[indices] - retry_times), previous, indices)
    assert np.max(np.abs(times[indices] - retry_times)) < 1e-9
    keep_retry: np.ndarray = ~np.isclose(retry_times, 0.2, atol=1e-10, rtol=0.0)
    assert int(np.sum(~keep_retry)) == 1
    direct: pd.DataFrame = pd.read_csv(root / 'event/direct_state_sources.csv')
    direct_sources: dict[str, str] = dict(zip(direct['andes_variable'], direct['veragrid_column']))
    offsets: list[float] = list(float(states[str(row['veragrid_column'])].iloc[0] - andes[str(row['andes_variable'])].iloc[0])
                                for _, row in direct.iterrows() if str(row['andes_variable']).startswith('delta '))
    angle_offset: float = float(np.median(np.array(offsets)))
    workbook: Path = root / 'wecc_full.xlsx'
    stabilizers: pd.DataFrame = pd.read_excel(workbook, sheet_name='ST2CUT')
    exciters: pd.DataFrame = pd.concat(list(pd.read_excel(workbook, sheet_name=sheet)[['idx', 'syn']]
                                            for sheet in ('ESST3A', 'EXST1', 'ESDC2A')), ignore_index=True)
    generators: pd.DataFrame = pd.read_excel(workbook, sheet_name='GENROU')
    linked: pd.DataFrame = stabilizers.merge(exciters, left_on='avr', right_on='idx',
                                              validate='many_to_one', suffixes=('', '_exciter'))
    linked = linked.merge(generators[['idx', 'gen', 'Sn']], left_on='syn', right_on='idx',
                          validate='many_to_one', suffixes=('', '_generator'))
    results: list[dict[str, str | float | int]] = list()
    for _, row in ledger.iterrows():
        label: str = str(row['andes_variable'])
        method: str = str(row['method'])
        source: str = str(row['veragrid_source'])
        if label in observable_columns:
            method = 'coupled algebraic observable'
            source = observable_columns[label]
            samples: np.ndarray = algebraic[source].to_numpy(dtype=float)
        elif method == 'coupled state':
            source = direct_sources[label]
            samples = states[source].to_numpy(dtype=float)
            if label.startswith('delta '):
                samples = samples - angle_offset
            else:
                pass
        elif method == 'offline meter replay':
            method = 'coupled meter state'
            source = meter_columns[label]
            samples = new_states[source].to_numpy(dtype=float)
        elif method == 'saved algebraic':
            samples = algebraic[source].to_numpy(dtype=float)
        elif method == 'reduced coupled state':
            samples = states[source].to_numpy(dtype=float)
        elif method == 'disabled input zero':
            samples = np.zeros(len(times))
        elif method in ('derived input signal', 'derived backward difference'):
            speed_match: re.Match[str] | None = re.fullmatch(r'([-\d.]+) \* \((omega GENROU \d+) - 1\)', source)
            st_power: re.Match[str] | None = re.fullmatch(r'([-\d.]+) \* (Te\d+) \* ([\d.]+) / ([\d.]+)', source)
            pss_power: re.Match[str] | None = re.fullmatch(r'(Te\d+) \* ([\d.]+) / ([\d.]+)', source)
            if speed_match is not None:
                samples = float(speed_match.group(1)) * (states[speed_match.group(2)].to_numpy(dtype=float) - 1.0)
            elif st_power is not None:
                samples = float(st_power.group(1)) * algebraic[st_power.group(2)].to_numpy(dtype=float) * float(st_power.group(3)) / float(st_power.group(4))
            else:
                assert pss_power is not None
                samples = algebraic[pss_power.group(1)].to_numpy(dtype=float) * float(pss_power.group(2)) / float(pss_power.group(3))
            if method == 'derived backward difference':
                samples = np.concatenate((np.array([np.nan]), np.diff(samples) / np.diff(times)))
            else:
                pass
        elif method == 'derived lead-lag signal':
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
            wash: np.ndarray = float(setting['T3']) / float(setting['T4']) * (first - states[f'WO_x ST2CUT {ordinal}'].to_numpy(dtype=float))
            memory: np.ndarray = states[f'LL1_x ST2CUT {ordinal}'].to_numpy(dtype=float)
            samples = memory + float(setting['T5']) / float(setting['T6']) * (wash - memory)
            if stage != 'LL2_x' and setting['T8'] != 0:
                memory = states[f'LL2_x ST2CUT {ordinal}'].to_numpy(dtype=float)
                samples = memory + float(setting['T7']) / float(setting['T8']) * (samples - memory)
            else:
                pass
        else:
            raise ValueError(f'Unknown mapping method: {method}')
        valid: np.ndarray = np.isfinite(samples)
        difference: np.ndarray = samples[valid] - andes[label].to_numpy(dtype=float)[valid]
        retry_valid: np.ndarray = keep_retry & np.isfinite(samples[indices])
        retry_difference: np.ndarray = samples[indices[retry_valid]] - retry[label].to_numpy(dtype=float)[retry_valid]
        results.append(dict(andes_variable=label, method=method, veragrid_source=source,
                            original_max_error=float(np.max(np.abs(difference))),
                            original_rmse=float(np.sqrt(np.mean(difference ** 2))),
                            retry_max_error=float(np.max(np.abs(retry_difference))),
                            retry_rmse=float(np.sqrt(np.mean(retry_difference ** 2))),
                            retry_samples=int(retry_valid.sum())))
    result: pd.DataFrame = pd.DataFrame(results)
    assert len(result) == 708 and not result['andes_variable'].duplicated().any()
    assert set(result['andes_variable']) == set(andes.columns[1:]) == set(retry.columns) - {'time_s'}
    result.to_csv(destination / 'state_accounting.csv', index=False)
    print(result['method'].value_counts().to_string())


if __name__ == '__main__':
    main(Path(__file__).resolve().parent / 'event_coupled_meters', False, False)
    main(Path(__file__).resolve().parent / 'event_stabilizer_observables', True, False)
    main(Path(__file__).resolve().parent / 'event_input_observables', True, True)
else:
    pass
