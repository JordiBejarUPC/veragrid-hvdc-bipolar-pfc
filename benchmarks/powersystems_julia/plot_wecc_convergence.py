"""Summarize WECC tolerance/step costs against independently tightened Julia references."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.figure import Figure
from numpy.typing import NDArray


def samples(path: Path) -> NDArray[np.float64]:
    """Read finite samples and preserve the last value at duplicate event times.

    :param path: CSV containing time and value.
    :returns: Chronologically ordered samples.
    """
    values: NDArray[np.float64] = np.loadtxt(path, delimiter=',', skiprows=1)
    if not np.all(np.isfinite(values)) or np.any(np.diff(values[:, 0]) < 0):
        raise ValueError(f'Invalid trajectory {path}')
    else:
        return values[np.r_[np.diff(values[:, 0]) > 0, True]]


def save(figure: Figure, output: Path, name: str) -> None:
    """Export raster and normalized vector figures.

    :param figure: Figure to export.
    :param output: Destination directory.
    :param name: Artifact stem.
    :returns: None.
    """
    figure.savefig(output/f'{name}.png', dpi=180, bbox_inches='tight')
    figure.savefig(output/f'{name}.svg', bbox_inches='tight', metadata=dict(Date=None))
    svg: Path = output/f'{name}.svg'
    svg.write_text('\n'.join(line.rstrip() for line in svg.read_text().splitlines())+'\n')
    plt.close(figure)


def summarize(output: Path, reference_name: str) -> None:
    """Compute cross-engine and within-engine convergence and produce a report.

    :param output: Completed convergence run directory.
    :param reference_name: Successful tightened Julia trajectory identifier.
    :returns: None.
    """
    verified: dict = json.loads((output/'verification.json').read_text())
    if verified['status'] != 'passed':
        raise RuntimeError('VeraGrid reset verification did not pass')
    else:
        plt.switch_backend('Agg')
    plt.rcParams.update({'font.size': 11, 'axes.spines.top': False, 'axes.spines.right': False})
    with (output/'veragrid.csv').open() as stream:
        rows: list[dict[str, str]] = [row for row in csv.DictReader(stream) if row['case'] not in ('warmup', 'baseline_repeat')]
    with (output/'julia.csv').open() as stream:
        julia_rows: list[dict[str, str]] = list(csv.DictReader(stream))
    reference: NDArray[np.float64] = samples(output/f'{reference_name}.csv')
    time: NDArray[np.float64] = reference[:, 0]
    if abs(time[0]) > 1e-12 or abs(time[-1]-5.) > 1e-9:
        raise RuntimeError('Tight Julia reference does not span five seconds')
    else:
        vera_finest: NDArray[np.float64] = samples(output/'finest.csv')
    finest_values: NDArray[np.float64] = np.interp(time, vera_finest[:, 0], vera_finest[:, 1])
    baseline_seconds: float = float(rows[0]['integration_s'])
    result: list[dict] = list()
    row: dict[str, str]
    for row in rows:
        curve: NDArray[np.float64] = samples(output/f"{row['case']}.csv")
        curve_values: NDArray[np.float64] = np.interp(time, curve[:, 0], curve[:, 1])
        error: NDArray[np.float64] = curve_values-reference[:, 1]
        self_error: NDArray[np.float64] = curve_values-finest_values
        result.append(dict(case=row['case'], atol=float(row['atol']), rtol=float(row['rtol']),
            maximum_step=float(row['maximum_step']), integration_s=float(row['integration_s']),
            slowdown=float(row['integration_s'])/baseline_seconds,
            accepted_steps=int(row['accepted_steps']), rejected_steps=int(row['rejected_steps']),
            saved_julia_rmse=float(row['saved_julia_rmse']),
            tight_julia_rmse=float(np.sqrt(np.mean(error**2))), tight_julia_max=float(np.max(abs(error))),
            vera_finest_max=float(np.max(abs(self_error)))))
    julia_convergence: list[dict] = list()
    for row in julia_rows:
        curve = samples(output/f"{row['case']}.csv")
        error = np.interp(time, curve[:, 0], curve[:, 1])-reference[:, 1]
        julia_convergence.append(dict(case=row['case'], integration_s=float(row['integration_s']),
            rmse_to_reference=float(np.sqrt(np.mean(error**2))), max_to_reference=float(np.max(abs(error)))))
    saved_reference: NDArray[np.float64] = samples(Path(__file__).resolve().parents[2]/'src/tests/data/powersystems_julia/wecc_240_rms_time_series.csv')
    saved_error: NDArray[np.float64] = np.interp(time, saved_reference[:, 0], saved_reference[:, 1])-reference[:, 1]
    with (output/'julia_failures.csv').open() as stream:
        failures: list[dict[str, str]] = list(csv.DictReader(stream))
    (output/'summary.json').write_text(json.dumps(dict(veragrid=result, julia_failures=failures,
        original_julia_reference_error=dict(rmse=float(np.sqrt(np.mean(saved_error**2))), maximum=float(np.max(abs(saved_error)))),
        julia=julia_convergence, verification=verified,
        reference=reference_name), indent=2)+'\n')
    with (output/'comparison.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(result[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(result)
    labels: list[str] = [entry['case'].replace('_', '\n') for entry in result]
    indices: NDArray[np.int64] = np.arange(len(result))
    figure, axes = plt.subplots(1, 2, figsize=(13, 5.4))
    axes[0].bar(indices, [entry['integration_s'] for entry in result], color='#2463a6')
    index: int
    entry: dict
    for index, entry in enumerate(result):
        axes[0].text(index, entry['integration_s']*1.04, f"{entry['integration_s']:.2f}s\n{entry['slowdown']:.2f}×", ha='center', fontsize=9)
    axes[0].margins(y=.2)
    axes[0].set_ylabel('Integration wall time (s)')
    axes[0].set_title('Compiled VeraGrid: tighter settings cost more')
    axes[1].plot(indices, [entry['saved_julia_rmse'] for entry in result], 'o--', color='#ed9c24', label='Against original Julia reference')
    axes[1].plot(indices, [entry['tight_julia_rmse'] for entry in result], 's-', color='#2463a6', label='Against tighter Julia reference')
    axes[1].set_yscale('log')
    axes[1].set_ylim(1e-6, 1e-3)
    axes[1].set_ylabel('Bus 1101 voltage RMSE (pu)')
    axes[1].set_title('Cross-engine agreement')
    axes[1].legend(fontsize=9)
    for index in range(2):
        axes[index].set_xticks(indices, labels)
        axes[index].grid(axis='y', alpha=.2)
        axes[index].set_axisbelow(True)
    figure.suptitle('WECC240 · five-second tolerance and step convergence', fontweight='bold', fontsize=17)
    figure.text(.5, .015, 'Single warm solve per setting; shared compiled model, fresh solver and event reset. Output interval fixed at 0.01 s.', ha='center', fontsize=9)
    figure.tight_layout(rect=(0, .05, 1, .94))
    save(figure, output, 'accuracy_cost')
    figure, axes = plt.subplots(2, 1, figsize=(11.5, 7), sharex=True, gridspec_kw={'height_ratios': [2., 1.]})
    baseline: NDArray[np.float64] = samples(output/'baseline.csv')
    baseline_values: NDArray[np.float64] = np.interp(time, baseline[:, 0], baseline[:, 1])
    julia_baseline: NDArray[np.float64] = samples(output/'julia_baseline.csv')
    julia_baseline_values: NDArray[np.float64] = np.interp(time, julia_baseline[:, 0], julia_baseline[:, 1])
    axes[0].plot(time, reference[:, 1], color='#ed9c24', linewidth=2.7, label='Julia tightened reference')
    axes[0].plot(time, finest_values, color='#2463a6', linewidth=1.7, linestyle='--', label='VeraGrid finest')
    axes[0].plot(time, baseline_values, color='#777777', linestyle=':', label='VeraGrid baseline')
    axes[0].plot(time, julia_baseline_values, color='#139b95', linestyle='-.', label='Julia baseline')
    axes[0].set_ylabel('Bus 1101 voltage (pu)')
    axes[0].legend(fontsize=9)
    axes[1].plot(time, finest_values-reference[:, 1], color='#2463a6', label='VeraGrid finest − Julia reference')
    axes[1].plot(time, baseline_values-reference[:, 1], color='#777777', linestyle=':', label='VeraGrid baseline − Julia reference')
    axes[1].plot(time, julia_baseline_values-reference[:, 1], color='#139b95', label='Julia baseline − Julia reference')
    axes[1].set_ylabel('Voltage difference (pu)')
    axes[1].set_xlabel('Time (s)')
    axes[1].legend(fontsize=9)
    for index in range(2):
        axes[index].axvline(1., color='#777777', linestyle=':')
        axes[index].grid(alpha=.2)
        axes[index].set_xlim(0, 5)
    figure.suptitle('WECC240 · do tighter trajectories agree?', fontweight='bold', fontsize=17)
    figure.tight_layout(rect=(0, 0, 1, .94))
    save(figure, output, 'convergence_trajectories')
    figure, axes = plt.subplots(1, 2, figsize=(12, 4.7), sharex=True)
    for index, name in enumerate(('baseline', 'combined', 'tight')):
        curve = samples(output/f'{name}.csv')
        axes[0].plot(time, np.interp(time, curve[:, 0], curve[:, 1])-finest_values, label=name)
    julia_names: list[str] = [row['case'] for row in julia_rows if row['case'] not in ('julia_warmup', reference_name)]
    for index, name in enumerate(julia_names):
        curve = samples(output/f'{name}.csv')
        axes[1].plot(time, np.interp(time, curve[:, 0], curve[:, 1])-reference[:, 1], label=name)
    for index in range(2):
        axes[index].set_xlabel('Time (s)')
        axes[index].set_ylabel('Difference from own reference (pu)')
        axes[index].legend(fontsize=9)
        axes[index].grid(alpha=.2)
    axes[0].set_title('VeraGrid convergence')
    axes[1].set_title('Julia convergence (successful runs)')
    figure.suptitle('Within-engine numerical convergence', fontweight='bold', fontsize=16)
    figure.tight_layout(rect=(0, 0, 1, .93))
    save(figure, output, 'within_engine_convergence')


def main() -> None:
    """Read a completed sweep and create the comparison artifacts.

    :returns: None.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--reference', default='julia_refined')
    args: argparse.Namespace = parser.parse_args()
    summarize(args.output, args.reference)


if __name__ == '__main__':
    main()
else:
    pass
