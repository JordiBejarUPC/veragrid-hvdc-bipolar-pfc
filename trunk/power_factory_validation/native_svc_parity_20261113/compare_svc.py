"""Compare exact native SVC inputs without treating convergence as model parity."""
import csv
import hashlib
import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def main() -> None:
    """Validate selectors, compare physical signals and save native/local overlays.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    manifest: dict[str, Any] = json.loads((root / 'native/manifest.json').read_text())
    metrics: list[dict[str, Any]] = list()
    figure: Any
    axes: Any
    figure, axes = plt.subplots(4, 2, figsize=(12, 12), sharex=True)
    selected: tuple[str, ...] = ('svc_ctrl_0', 'svc_ctrl_2', 'svc_droop', 'svc_bus_target')
    case: dict[str, Any]
    for case in manifest['cases']:
        label: str = case['label']
        path: Path = root / 'native' / (label + '.dgs')
        if hashlib.sha256(path.read_bytes()).hexdigest() != case['sha256']:
            raise ValueError('Native input hash mismatch: ' + label)
        else:
            pass
        # Require the exported row to preserve every selected control menu field.
        lines: list[str] = path.read_text().splitlines()
        header_index: int = next(index for index, line in enumerate(lines) if line.startswith('$$ElmSvs;'))
        header: list[str] = list(cell.split('(')[0] for cell in next(csv.reader((lines[header_index],), delimiter=';'))[1:])
        values: list[str] = next(csv.reader((lines[header_index + 1].strip(),), delimiter=';'))
        record: dict[str, str] = dict(zip(header, values))
        field: str
        for field in ('i_ctrl', 'i_droop', 'uset_mode', 'iAstabint', 'nfixcap'):
            if int(record[field]) != case['settings'][field]:
                raise ValueError('Native selector mismatch: ' + label + ' ' + field)
            else:
                pass
        mode: str
        for mode in ('baseline', 'fault'):
            evidence: list[dict[str, Any]] = json.loads((root / ('veragrid_' + mode) / 'validation.json').read_text())
            row: dict[str, Any] = next(item for item in evidence if Path(item['file']).stem == label)
            completed: bool = bool(row.get('initialized', False) and row.get('rms_converged', False) and row.get('finite', False) and row.get('final_time_s', 0.) >= .4 - 1e-9)
            if completed:
                native: Any = np.genfromtxt(root / 'native' / (label + '_' + mode + '_powerfactory.csv'), delimiter=',', names=True)
                local: Any = np.genfromtxt(root / ('veragrid_' + mode) / Path(row['trace']).name, delimiter=',', names=True)
                # Keep the last native record at an event timestamp.
                keep: np.ndarray = np.r_[np.flatnonzero(np.diff(native['time_s']) > 1e-10), len(native) - 1]
                native = native[keep]
                signal_index: int
                native_name: str
                local_name: str
                native_scale: float
                for signal_index, native_name, local_name, native_scale in ((0, 'q_mvar', 'Native_SVC_Q', -1.), (1, 'voltage_pu', 'Native_SVC_Vm', 1.)):
                    t: np.ndarray = local['time_s']
                    valid: np.ndarray = (t >= native['time_s'][0]) & (t <= native['time_s'][-1])
                    instant: float
                    for instant in (.1, .2):
                        valid &= np.abs(t - instant) > .002
                    reference: np.ndarray = np.interp(t, native['time_s'], native[native_name] * native_scale)
                    error: np.ndarray = local[local_name] - reference
                    metrics.append(dict(case=label, mode=mode, signal='injected_q_mvar' if signal_index == 0 else 'voltage_pu',
                        native_initial=float(reference[0]), veragrid_initial=float(local[local_name][0]),
                        max_abs_error=float(np.max(np.abs(error[valid]))), rmse=float(np.sqrt(np.mean(error[valid] ** 2))),
                        native_range=float(np.ptp(native[native_name])), samples=len(t), completed=True))
                    if mode == 'fault' and label in selected:
                        axis: Any = axes[selected.index(label), signal_index]
                        axis.plot(native['time_s'], native[native_name] * native_scale, label='PowerFactory', linewidth=1.8)
                        axis.plot(t, local[local_name], label='VeraGrid', linestyle='--')
                        axis.axvspan(.1, .2, alpha=.1, color='grey')
                        axis.set_title(label + ': ' + ('injected Q (MVAr)' if signal_index == 0 else 'voltage (pu)'))
                        axis.grid(alpha=.3)
                        axis.legend()
                    else:
                        pass
            else:
                metrics.append(dict(case=label, mode=mode, completed=False, error=row.get('error', None)))
    figure.suptitle('New built-in ElmSvs benchmark: native versus VeraGrid\n50 ohm terminal fault from 0.1 to 0.2 s; held native RMS susceptance')
    figure.tight_layout(rect=(0, 0, 1, .95))
    figure.savefig(root / 'trajectory_comparison.png', dpi=150)
    plt.close(figure)
    (root / 'metrics.json').write_text(json.dumps(metrics, indent=2) + '\n')


if __name__ == '__main__':
    main()
else:
    pass
