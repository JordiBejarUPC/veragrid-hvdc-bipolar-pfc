"""Summarize fresh physical trajectory comparisons on a fixed common time window."""
import json
from pathlib import Path
from typing import Any

import numpy as np


def read_trace(path: Path) -> np.ndarray:
    """Retain the final value at duplicate native event timestamps.

    :param path: CSV with a time_s column.
    :return: Structured channel array with strictly increasing times.
    """
    values: np.ndarray = np.genfromtxt(path, delimiter=',', names=True)
    keep: np.ndarray = np.r_[np.flatnonzero(np.diff(values['time_s']) > 1e-10), len(values) - 1]
    return values[keep]


def channel_errors(native: np.ndarray, local: np.ndarray, channels: tuple[tuple[str, str], ...]) -> dict[str, Any]:
    """Compare unscaled values away from both fault discontinuities.

    :param native: Native channel samples.
    :param local: Production VeraGrid channel samples.
    :param channels: Native and local signal names.
    :return: Absolute physical errors and reference excursions.
    """
    times: np.ndarray = local['time_s']
    selected: np.ndarray = (times > .003) & (times <= native['time_s'][-1]) & (np.abs(times - .1) > .005) & (np.abs(times - .2) > .005)
    result: dict[str, Any] = dict()
    native_name: str
    local_name: str
    for native_name, local_name in channels:
        reference: np.ndarray = np.interp(times[selected], native['time_s'], native[native_name])
        difference: np.ndarray = local[local_name][selected] - reference
        result[native_name] = dict(max_abs_error=float(np.max(np.abs(difference))),
            rmse=float(np.sqrt(np.mean(difference ** 2))), final_error=float(difference[-1]),
            native_peak_to_peak=float(np.ptp(native[native_name])))
    return result


def main() -> None:
    """Write numerical evidence without turning execution coverage into a parity claim.

    :return: None.
    """
    directory: Path = Path(__file__).resolve().parent
    previous: Path = directory.parent / 'native_contract_validation_20261113'
    report: dict[str, Any] = dict(exclusion_window_s=.005, elmlod=list(), synchronous=list())
    folder: str
    record: dict[str, Any]
    for folder in ('elmlod_fault_comparison', 'elmlod_halfstep'):
        evidence: dict[str, Any] = json.loads((previous / folder / 'comparison.json').read_text())
        for record in evidence['files']:
            native: np.ndarray = read_trace(previous / 'elmlod_native' / ('load_' + record['label'] + '.csv'))
            local: np.ndarray = read_trace(previous / folder / record['trace'])
            report['elmlod'].append(dict(label=record['label'], step_s=evidence['step_s'],
                errors=channel_errors(native, local, (('load_p_mw', 'load_p_mw'), ('load_q_mvar', 'load_q_mvar'), ('voltage_pu', 'voltage_pu')))))
    for folder in ('synchronous_baseline', 'synchronous_fault', 'synchronous_halfstep', 'synchronous_fixed_fault'):
        records: list[dict[str, Any]] = json.loads((directory / folder / 'validation.json').read_text())
        for record in records:
            label: str = Path(record['file']).stem
            mode: str = 'baseline' if folder == 'synchronous_baseline' else 'fault'
            native = read_trace(directory / 'synchronous_native' / (label + '_' + mode + '_powerfactory.csv'))
            local = read_trace(Path(record['trace']))
            report['synchronous'].append(dict(label=label, run=folder,
                initialized=record['initialized'], converged=record['rms_converged'], final_time_s=record['final_time_s'],
                errors=channel_errors(native, local, (('p_mw', 'G2_P'), ('q_mvar', 'G2_Q'), ('voltage_pu', 'G2_Vm')))))
    report['additional_synchronous'] = list()
    for folder in ('additional_baseline', 'additional_fault'):
        records = json.loads((directory / folder / 'validation.json').read_text())
        for record in records:
            label = Path(record['file']).stem
            mode = 'baseline' if folder == 'additional_baseline' else 'fault'
            report['additional_synchronous'].append(dict(label=label, run=folder,
                completed=record['initialized'] and record['rms_converged'],
                errors=channel_errors(read_trace(directory / 'additional_native' / (label + '_' + mode + '_powerfactory.csv')),
                    read_trace(Path(record['trace'])),
                    (('p_mw', 'G2_P'), ('q_mvar', 'G2_Q'), ('voltage_pu', 'G2_Vm')))))
    genstat: dict[str, Any] = json.loads((directory / 'genstat_after_fix/comparison_0.001.json').read_text())
    report['genstat'] = list(dict(label=record['label'], completed=all(run['passed'] for run in record['runs']),
        q_metrics=record['metrics']['generator_q_mvar']) for record in genstat['cases'])
    classical_record: dict[str, Any] = json.loads((directory / 'classical_fixed/validation.json').read_text())[0]
    report['classical_model_contract'] = dict(states=classical_record['states'],
        completed=classical_record['initialized'] and classical_record['rms_converged'],
        errors=channel_errors(read_trace(directory / 'classical_native/syn_classical_contract_fault_powerfactory.csv'),
            read_trace(Path(classical_record['trace'])),
            (('p_mw', 'G2_P'), ('q_mvar', 'G2_Q'), ('voltage_pu', 'G2_Vm'))))
    maga_record: dict[str, Any] = json.loads((directory / 'maga_fixed.json').read_text())
    report['maga_reference_after_fix'] = dict(completed=maga_record['passed'], event=maga_record['event'],
        errors=channel_errors(read_trace(directory / 'maga_native/syn_maga_step_powerfactory.csv'),
            read_trace(directory / maga_record['trace']),
            (('p_mw', 'G2__p_mw'), ('q_mvar', 'G2__q_mvar'), ('voltage_pu', 'G2__voltage_pu'))))
    (directory / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
else:
    pass
