"""Retain native/controller workflow evidence and plot physical step transitions."""
import json
import shutil
import sys
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def main() -> None:
    """Collect passed-run metrics and draw reproducible native/local overlays.

    :return: None.
    """
    output: Path = Path(__file__).resolve().parent
    repository: Path = output.parents[2]
    native_directory: Path = repository / 'src/tests/data/grids/DGS/native_elmshnt_pf2024_20261113/controller_reference'
    evidence_directory: Path = Path(sys.argv[1])
    records: list[dict[str, Any]] = list()
    output_traces: Path = output / 'veragrid'
    output_traces.mkdir(exist_ok=True)
    # Each test owns one independent import or reopen and a complete RMS solve.
    for path in sorted(evidence_directory.rglob('metrics.json')):
        record: dict[str, Any] = json.loads(path.read_text())
        refinement: str = ('_h' + str(record['step_s']).replace('.', 'p')) if record['step_s'] != .001 else ''
        filename: str = record['case'] + ('_fault' if record['disturbed'] else '_baseline') + ('_reopened' if record['reopened'] else '') + refinement + '.csv'
        shutil.copy2(path.parent / 'veragrid.csv', output_traces / filename)
        record['local_trace'] = 'veragrid/' + filename
        records.append(record)
    (output / 'metrics.json').write_text(json.dumps(records, indent=2) + '\n')
    manifest: dict[str, Any] = json.loads((native_directory / 'manifest.json').read_text())
    figure: Any
    axes: Any
    figure, axes = plt.subplots(3, 2, figsize=(12, 9), sharex=True)
    for index, label in enumerate(('voltage_discrete', 'voltage_reset', 'voltage_reactor')):
        configuration: dict[str, Any] = next(row for row in manifest['files'] if row['label'] == label)
        native: Any = np.genfromtxt(native_directory / (label + '_fault.csv'), delimiter=',', names=True)
        local: Any = np.genfromtxt(output_traces / (label + '_fault.csv'), delimiter=',', names=True)
        orientation: float = 1.0 if configuration.get('reactor', False) else -1.0
        native_steps: np.ndarray = orientation * native['q_mvar_consumed'] / native['voltage_pu'] ** 2
        for column, native_values, local_values, caption in (
            (0, native_steps, local['steps'], 'Connected bank steps'),
            (1, native['voltage_pu'], local['voltage_pu'], 'Terminal voltage (pu)')):
            axis: Any = axes[index, column]
            axis.plot(native['time_s'], native_values, label='PowerFactory', color='#1464a5', linewidth=2.)
            axis.plot(local['time_s'], local_values, label='VeraGrid', color='#db701a', linestyle='--', linewidth=1.6)
            axis.set_title(label + ': ' + caption)
            axis.grid(alpha=.25)
            axis.legend()
            axis.set_xlabel('Time (s)')
    figure.suptitle('ElmShnt automatic RMS step control — native PowerFactory versus VeraGrid\nTctrl = 50 ms; short violations cancel the pending switch; reactor direction reverses')
    figure.tight_layout(rect=(0., 0., 1., .94))
    figure.savefig(output / 'controller_comparison.png', dpi=150)
    plt.close(figure)
    summary: dict[str, Any] = dict(runs=len(records),
        maximum_switch_time_error_s=max(record['max_switch_time_error_s'] for record in records),
        maximum_voltage_error_pu=max(record['max_voltage_error_pu'] for record in records),
        maximum_q_error_mvar=max(record['max_q_error_mvar'] for record in records))
    (output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
else:
    pass
