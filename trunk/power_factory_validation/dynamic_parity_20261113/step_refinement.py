"""Summarize step refinement and the independently verified saturation correction."""
import json
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np

from trunk.power_factory_validation.dynamic_parity_20261113.summarize_parity import channel_errors, read_trace


def compare_folder(directory: Path, folder: str, native_folder: str) -> list[dict[str, Any]]:
    """Compare completed physical runs while excluding the legacy selector-less classical file.

    :param directory: Validation evidence root.
    :param folder: Local validation directory.
    :param native_folder: Exact native references.
    :return: Error records at the recorded step size.
    """
    records: list[dict[str, Any]] = json.loads((directory / folder / 'validation.json').read_text())
    comparisons: list[dict[str, Any]] = list()
    for record in records:
        label: str = Path(record['file']).stem
        if label != 'syn_classical':
            # This older classical file lacks model_inp; it cannot certify the
            # source electrical model. Its corrected export has a separate test.
            native: np.ndarray = read_trace(directory / native_folder / (label + '_fault_powerfactory.csv'))
            computed: np.ndarray = read_trace(Path(record['trace']))
            comparisons.append(dict(label=label, folder=folder, step_s=record['step_s'],
                complete=record['initialized'] and record['rms_converged'] and record['finite'],
                errors=channel_errors(native, computed,
                    (('p_mw', 'G2_P'), ('q_mvar', 'G2_Q'), ('voltage_pu', 'G2_Vm')))))
        else:
            pass
    return comparisons


def main() -> None:
    """Save unscaled physical errors and representative before/after overlays.

    :return: None.
    """
    directory: Path = Path(__file__).resolve().parent
    report: dict[str, Any] = dict(exclusion_window_s=.005, before=list(), after=list())
    folder: str
    for folder in ('synchronous_fixed_fault', 'refinement_05ms', 'refinement_025ms', 'refinement_0125ms'):
        report['before'].extend(compare_folder(directory, folder, 'synchronous_native'))
    for folder in ('saturation_fixed_025ms', 'saturation_fixed_0125ms'):
        report['after'].extend(compare_folder(directory, folder, 'synchronous_native'))
    report['after'].extend(compare_folder(directory, 'additional_saturation_fixed', 'additional_native'))
    report['after'].extend(compare_folder(directory, 'scpt_saturation_fixed_0125ms', 'additional_native'))
    report['both_simulators_0125ms'] = compare_folder(directory, 'saturation_fixed_0125ms', 'synchronous_native_fine')
    report['both_simulators_0125ms'].extend(compare_folder(directory, 'scpt_saturation_fixed_0125ms', 'synchronous_native_fine'))
    report['maga'] = list()
    for folder in ('maga_saturation_fixed', 'maga_saturation_fixed_0125ms'):
        record: dict[str, Any] = json.loads((directory / folder / 'validation.json').read_text())
        report['maga'].append(dict(step_s=record['step_s'], complete=record['passed'],
            errors=channel_errors(read_trace(directory / 'maga_native/syn_maga_step_powerfactory.csv'),
                read_trace(directory / folder / record['trace']),
                (('p_mw', 'G2__p_mw'), ('q_mvar', 'G2__q_mvar'), ('voltage_pu', 'G2__voltage_pu')))))
    record = json.loads((directory / 'maga_saturation_fixed_0125ms/validation.json').read_text())
    report['maga_both_simulators_0125ms'] = channel_errors(
        read_trace(directory / 'native_maga_fine/syn_maga_step_powerfactory.csv'),
        read_trace(directory / 'maga_saturation_fixed_0125ms' / record['trace']),
        (('p_mw', 'G2__p_mw'), ('q_mvar', 'G2__q_mvar'), ('voltage_pu', 'G2__voltage_pu')))
    native_fine: np.ndarray = read_trace(directory / 'native_standard_fine/syn_standard_fine_fault_powerfactory.csv')
    report['native_step_refinement'] = channel_errors(native_fine,
        read_trace(directory / 'synchronous_native/syn_standard_fault_powerfactory.csv'),
        (('p_mw', 'p_mw'), ('q_mvar', 'q_mvar'), ('voltage_pu', 'voltage_pu')))
    (directory / 'step_refinement.json').write_text(json.dumps(report, indent=2) + '\n')
    # Plot physical trajectories without offsets or amplitude normalization.
    figure: Any
    axes: Any
    figure, axes = plt.subplots(2, 3, figsize=(13, 7), sharex=True)
    row: int
    label: str
    for row, label in enumerate(('syn_standard', 'syn_pss')):
        native: np.ndarray = read_trace(directory / 'synchronous_native_fine' / (label + '_fault_powerfactory.csv'))
        column: int
        native_name: str
        local_name: str
        unit: str
        for column, (native_name, local_name, unit) in enumerate((('p_mw', 'G2_P', 'MW'), ('q_mvar', 'G2_Q', 'MVAr'), ('voltage_pu', 'G2_Vm', 'pu'))):
            axis: Any = axes[row, column]
            axis.plot(native['time_s'], native[native_name], color='black', label='PowerFactory')
            for folder, legend, color in (('refinement_0125ms', 'Before fix, 0.125 ms', '#bc5555'), ('saturation_fixed_0125ms', 'After fix, 0.125 ms', '#008b8b')):
                records: list[dict[str, Any]] = json.loads((directory / folder / 'validation.json').read_text())
                record = next(item for item in records if Path(item['file']).stem == label)
                local: np.ndarray = read_trace(Path(record['trace']))
                axis.plot(local['time_s'], local[local_name], '--', color=color, label=legend)
            axis.set_title(label.removeprefix('syn_') + ': ' + unit)
            axis.grid(alpha=.25)
            axis.set_xlabel('Time [s]')
    axes[0, 0].legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(directory / 'saturation_fix_overlays.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
