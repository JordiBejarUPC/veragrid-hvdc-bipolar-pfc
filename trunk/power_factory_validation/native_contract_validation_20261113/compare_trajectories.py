"""Compare physical output traces without filling failed or missing simulations."""
import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def main() -> None:
    """Write overlays and error metrics on the shared time interval.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    rows: list[dict[str, Any]] = list()
    figure: Any
    axes: Any
    figure, axes = plt.subplots(3, 3, figsize=(14, 10), sharex=True)
    for case_index, label in enumerate(('asm_generator', 'asm_double_rotor', 'asm_saturation')):
        for mode in ('baseline', 'fault'):
            native: Any = np.genfromtxt(root / 'native' / (label + '_' + mode + '_powerfactory.csv'), delimiter=',', names=True)
            evidence: list[dict[str, Any]] = json.loads((root / ('veragrid_' + mode) / 'validation.json').read_text())
            record: dict[str, Any] = next(row for row in evidence if Path(row['file']).stem == label)
            local: Any = np.genfromtxt(root / ('veragrid_' + mode) / Path(record['trace']).name, delimiter=',', names=True, deletechars='')
            # Native events can generate duplicate timestamps; retain the post-event row.
            keep: np.ndarray = np.r_[np.flatnonzero(np.diff(native['time_s']) > 1e-10), len(native) - 1]
            native = native[keep]
            local_names: tuple[str, ...] = ('Native asynchronous machine_P', 'Native asynchronous machine_Q', 'Native asynchronous machine_Vm')
            for signal_index, native_name in enumerate(('p_mw', 'q_mvar', 'voltage_pu')):
                local_name: str = local_names[signal_index].replace(' ', '_')
                t: np.ndarray = local['time_s']
                # Only compare within recorded coverage, avoiding interpolation across event jumps.
                valid: np.ndarray = (t >= native['time_s'][0]) & (t <= native['time_s'][-1])
                for instant in (.1, .2):
                    valid &= np.abs(t - instant) > .002
                reference: np.ndarray = np.interp(t, native['time_s'], native[native_name])
                error: np.ndarray = local[local_name] - reference
                rows.append(dict(case=label, mode=mode, signal=native_name,
                    max_abs_error=float(np.max(np.abs(error[valid]))), rmse=float(np.sqrt(np.mean(error[valid] ** 2))),
                    initial_error=float(error[0]), final_error=float(error[-1]),
                    native_min=float(np.min(native[native_name])), native_max=float(np.max(native[native_name])),
                    local_min=float(np.min(local[local_name])), local_max=float(np.max(local[local_name]))))
                if mode == 'fault':
                    axis: Any = axes[case_index, signal_index]
                    axis.plot(native['time_s'], native[native_name], label='PowerFactory', linewidth=1.8)
                    axis.plot(t, local[local_name], label='VeraGrid', linewidth=1.4, linestyle='--')
                    axis.axvspan(.1, .2, color='grey', alpha=.12)
                    axis.set_title(label + ': ' + native_name)
                    axis.grid(alpha=.3)
                    axis.legend()
                else:
                    pass
    figure.suptitle('Native ElmAsm fault response: 50 ohm fault at 0.1–0.2 s\nVeraGrid uses a synchronous-machine fallback; these curves do not establish model support')
    figure.tight_layout(rect=(0, 0, 1, .94))
    figure.savefig(root / 'trajectory_comparison.png', dpi=150)
    plt.close(figure)
    (root / 'trajectory_metrics.json').write_text(json.dumps(rows, indent=2) + '\n')
    # Preserve successful native BESS references without fabricating a VeraGrid curve.
    bess_figure: Any
    bess_axes: Any
    bess_figure, bess_axes = plt.subplots(2, 3, figsize=(14, 7), sharex=True)
    for case_index, label in enumerate(('bess_source_1', 'bess_source_0')):
        for mode in ('baseline', 'fault'):
            native = np.genfromtxt(root / 'native_unbalanced_bess' / (label + '_' + mode + '_powerfactory.csv'), delimiter=',', names=True)
            for signal_index, native_name in enumerate(('p_mw', 'q_mvar', 'voltage_pu')):
                axis = bess_axes[case_index, signal_index]
                axis.plot(native['time_s'], native[native_name], label='PowerFactory ' + mode,
                    linestyle='--' if mode == 'baseline' else '-')
                axis.set_title(label + ': ' + native_name)
                axis.grid(alpha=.3)
                axis.legend()
    bess_figure.suptitle('BESS native unbalanced RMS references, 50 ohm fault at 0.1–0.2 s\nVeraGrid initialization fails: no valid local trajectory to overlay')
    bess_figure.tight_layout(rect=(0, 0, 1, .92))
    bess_figure.savefig(root / 'bess_native_reference.png', dpi=150)
    plt.close(bess_figure)


if __name__ == '__main__':
    main()
else:
    pass
