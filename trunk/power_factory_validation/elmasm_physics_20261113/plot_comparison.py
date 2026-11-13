"""Plot native and imported induction-machine trajectories with step refinement."""
import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def main() -> None:
    """Normalize motor power orientation and compare only actual recorded traces.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    metrics: list[dict[str, Any]] = list()
    figure: Any
    axes: Any
    figure, axes = plt.subplots(2, 3, figsize=(14, 7), sharex=True)
    for case_index, label in enumerate(('asm_generator', 'asm_motor')):
        sign: float = 1.0 if label == 'asm_generator' else -1.0
        native: np.ndarray = np.genfromtxt(root / 'native' / (label + '_fault_powerfactory.csv'), delimiter=',', names=True)
        keep: np.ndarray = np.r_[np.flatnonzero(np.diff(native['time_s']) > 1e-10), len(native) - 1]
        native = native[keep]
        for signal_index, native_name, local_name, gain in (
            (0, 'p_mw', 'Native_asynchronous_machine_P', sign),
            (1, 'q_mvar', 'Native_asynchronous_machine_Q', sign),
            (2, 'voltage_pu', 'Native_asynchronous_machine_Vm', 1.0),
        ):
            axis: Any = axes[case_index, signal_index]
            axis.plot(native['time_s'], gain * native[native_name], color='black', linewidth=1.7, label='PowerFactory')
            for folder, step, color in (('fault_1ms', .001, 'tab:red'), ('fault_quarter', .00025, 'tab:blue'), ('fault_eighth', .000125, 'tab:orange')):
                evidence: list[dict[str, Any]] = json.loads((root / folder / 'validation.json').read_text())
                record: dict[str, Any] = next(row for row in evidence if Path(row['file']).stem == label)
                local: np.ndarray = np.genfromtxt(root / folder / Path(record['trace']).name, delimiter=',', names=True)
                times: np.ndarray = local['time_s']
                mask: np.ndarray = (np.abs(times - .1) > .002) & (np.abs(times - .2) > .002)
                expected: np.ndarray = gain * np.interp(times, native['time_s'], native[native_name])
                error: np.ndarray = local[local_name] - expected
                metrics.append(dict(case=label, signal=native_name, step_s=step,
                    max_abs_error=float(np.max(np.abs(error[mask]))), rmse=float(np.sqrt(np.mean(error[mask] ** 2))),
                    initial_error=float(error[0]), final_error=float(error[-1])))
                axis.plot(times, local[local_name], color=color, linestyle='--', linewidth=1.1, label=str(step * 1000) + ' ms BE')
            axis.axvspan(.1, .2, color='grey', alpha=.12)
            axis.set_title(label + ': ' + native_name + (' (network injection)' if signal_index < 2 else ''))
            axis.grid(alpha=.3)
            axis.legend(fontsize=8)
    figure.suptitle('Physical single-cage induction models: native fault comparison\n50 ohm fault at 0.1–0.2 s; backward Euler step refinement')
    figure.tight_layout(rect=(0, 0, 1, .93))
    figure.savefig(root / 'comparison.png', dpi=150)
    plt.close(figure)
    (root / 'metrics.json').write_text(json.dumps(metrics, indent=2) + '\n')


if __name__ == '__main__':
    main()
else:
    pass
