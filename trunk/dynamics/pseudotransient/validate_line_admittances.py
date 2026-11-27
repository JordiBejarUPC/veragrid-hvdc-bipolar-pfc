"""Compare static PF line stamps with PI, Bergeron and JMarti EMT admittances.

Run from the repository root with PYTHONPATH=src and myenv. No PF is rerun:
this compares terminal operators, independently of load and initialization.
JMARTI uses reciprocal current maps Ti=Tv^-T, with both terminal currents entering
its full phase-port operator; voltage and current maps must not be interchanged.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

import VeraGridEngine.api as gce
from VeraGridEngine.Devices.Branches.jmarti_line_data import JMartiModeRuntimeData
from VeraGridEngine.Devices.Dynamic.static_parameter_mapping_unified import build_line_static_matrices
from VeraGridEngine.Simulations.EMT.JMARTI_Sim.jmarti_fit_options import JMartiFitOptions
from VeraGridEngine.Simulations.EMT.JMARTI_Sim.jmarti_fit_workflow import (
    build_jmarti_fit_bundle_from_frequency_samples, build_jmarti_frequency_samples_from_line,
)
from VeraGridEngine.Simulations.EMT.JMARTI_Sim.jmarti_frequency_samples import build_jmarti_frequency_samples
from VeraGridEngine.Simulations.EMT.JMARTI_Sim.jmarti_runtime import JMartiHistoryRuntime, set_jmarti_line_fit_bundle
from VeraGridEngine.Templates.Emt.line.bergeron_line_emt_template import (
    BergeronHistoryRuntime, get_bergeron_line_emt_template,
)
from VeraGridEngine.Templates.Emt.line.jmarti_line_emt_template import get_jmarti_line_emt_template


def build_line(case: str):
    grid = gce.MultiCircuit(name='Line admittance audit', Sbase=100., fbase=50.)
    source = gce.Bus(name='From', Vnom=230.)
    target = gce.Bus(name='To', Vnom=230.)
    grid.add_bus(source)
    grid.add_bus(target)
    line = gce.Line(name=case, bus_from=source, bus_to=target,
                    r=.015, x=.12, b=.02, length=10.)
    if case == 'plain':
        line.R0, line.X0, line.B0 = .045, .36, .01
        line.R2, line.X2, line.B2 = line.R, line.X, line.B
        line.fill_3_phase_from_sequence()
    else:
        tower = gce.OverheadLineType(name='Untransposed tower', Vnom=230.)
        wire = gce.Wire(name='Conductor', diameter=30., r=.08, max_current=2.)
        for phase, x, height in ((1, -8., 25.), (2, 0., 32.), (3, 8., 25.)):
            tower.add_wire_relationship(wire, xpos=x, ypos=height, phase=phase)
        tower.compute()
        line.apply_template(tower, grid.Sbase, grid.fBase)
    grid.add_line(line)
    return grid, line


def pi_stamp(series_admittance, half_shunt):
    return np.block([[series_admittance + half_shunt, -series_admittance],
                     [-series_admittance, series_admittance + half_shunt]])


def static_stamps(line):
    # Same storage conversion used by circuit_to_data's PF3 line compiler.
    series = line.ys.values[1:4, 1:4]
    half_shunt = line.ysh.values[1:4, 1:4] * 1e-6 / 2
    phase_stamp = pi_stamp(series, half_shunt)
    scalar_series = 1 / complex(line.R, line.X)
    scalar_half_shunt = complex(line.G, line.B) / 2
    balanced_stamp = np.array([[scalar_series + scalar_half_shunt, -scalar_series],
                              [-scalar_series, scalar_series + scalar_half_shunt]])
    return phase_stamp, balanced_stamp


def positive_sequence(matrix):
    rotation = np.exp(-2j * np.pi * np.arange(3) / 3)
    return np.array([[np.vdot(rotation, matrix[i:i+3, j:j+3] @ rotation) / 3
                      for j in (0, 3)] for i in (0, 3)])


def pi_emt_admittance(grid, line, step=None):
    resistance, inductance, half_capacitance, half_conductance = build_line_static_matrices(grid, line)
    omega = 2 * np.pi * grid.fBase
    # For trapezoidal integration, d/dt -> (2/h)*(z-1)/(z+1).
    effective_omega = omega if step is None else 2 / step * np.tan(omega * step / 2)
    series = np.linalg.inv(resistance + 1j * effective_omega * inductance)
    return pi_stamp(series, half_conductance + 1j * effective_omega * half_capacitance)


def fit_jmarti(grid, line, geometry):
    if geometry:
        samples = build_jmarti_frequency_samples_from_line(
            line=line, phase_n=False, phase_a=True, phase_b=True, phase_c=True,
            low_hz=10., high_hz=5000., sample_count=64,
            nominal_frequency_hz=grid.fBase, sbase_mva=grid.Sbase,
        )
    else:
        resistance, inductance, half_capacitance, half_conductance = build_line_static_matrices(grid, line)
        frequencies = np.geomspace(10., 5000., 64)
        omega = 2 * np.pi * frequencies[:, None, None]
        length_m = line.length * 1000.
        samples = build_jmarti_frequency_samples(
            frequency_hz=frequencies,
            z_per_length=(resistance + 1j * omega * inductance) / length_m,
            y_per_length=2 * (half_conductance + 1j * omega * half_capacitance) / length_m,
            line_length_m=length_m, phase_labels=('A', 'B', 'C'),
        )
    return build_jmarti_fit_bundle_from_frequency_samples(
        samples=samples, options=JMartiFitOptions(forced_model_order=4, vf_max_iterations=8),
    )


def jmarti_admittance(runtime: JMartiHistoryRuntime, frequency: float) -> np.ndarray:
    """Evaluate the discrete phase-port operator using reciprocal current coordinates.

    :param runtime: Initialized JMARTI realization providing modal filters and delays.
    :param frequency: Harmonic frequency in Hz at which the runtime is evaluated.
    :return: Complex admittance ordered from phases then to phases, both currents inward.
    """
    modes: tuple[JMartiModeRuntimeData, ...] = runtime.runtime_data.get_mode_data()
    count: int = len(modes)
    inverse: np.ndarray = runtime.runtime_data.get_modal_transform_inv()
    modal_stamps: np.ndarray = np.empty((count, 2, 2), dtype=complex)
    phase_stamp: np.ndarray = np.empty((2 * count, 2 * count), dtype=complex)
    response: np.ndarray = np.zeros((2 * count, 2 * count), dtype=complex)
    sign: int
    index: int
    mode: JMartiModeRuntimeData
    row: int
    column: int
    # Preserve the real-output projection of the discrete filters at both signed frequencies.
    for sign in (1, -1):
        advance: complex = np.exp(sign * 2j * np.pi * frequency * runtime.h)
        for index, mode in enumerate(modes):
            characteristic: complex = mode.get_yc_constant_term() + np.sum(
                mode.get_yc_beta() / (advance - mode.get_yc_alpha()))
            residual: complex = mode.get_hres_constant_term() + np.sum(
                mode.get_hres_beta() / (advance - mode.get_hres_alpha()))
            fraction: float = mode.get_residual_delay_s() / runtime.h
            delay: complex = advance ** (-mode.get_delay_step_count()) * (1 - fraction + fraction / advance)
            propagation: complex = residual * delay
            # Eliminate outgoing waves without changing filter timing or fractional-delay interpolation.
            modal_stamps[index] = characteristic / (1 - propagation**2) * np.asarray(
                ((1 + propagation**2, -2 * propagation),
                 (-2 * propagation, 1 + propagation**2)), dtype=complex)
        # Vmodal=Tv^-1 Vphase, whereas Iphase=Tv^-T Imodal: this is a congruence, not similarity.
        for row in range(2):
            for column in range(2):
                phase_stamp[row * count:(row + 1) * count, column * count:(column + 1) * count] = (
                    inverse.T @ np.diag(modal_stamps[:, row, column]) @ inverse)
        if sign == 1:
            response += phase_stamp
        else:
            response += phase_stamp.conj()
    return response / 2


def difference(actual, reference, tolerance):
    if not np.all(np.isfinite(actual)):
        raise ValueError('Nonfinite terminal admittance')
    relative = float(np.linalg.norm(actual - reference) / np.linalg.norm(reference))
    return dict(relative_frobenius_error=relative,
                maximum_entry_error_pu=float(np.max(abs(actual - reference))),
                coincides_within_tolerance=bool(relative <= tolerance))


def audit(args):
    rows, matrices = [], {}
    for case in ('plain', 'tower'):
        grid, line = build_line(case)
        phase_reference, balanced_reference = static_stamps(line)
        matrices[case + '_static_pf3'] = phase_reference
        matrices[case + '_static_balanced'] = balanced_reference
        modes = ('pi_continuous', 'pi_trapezoidal', 'bergeron', 'jmarti_nominal_rlgc')
        if case == 'tower':
            modes += ('jmarti_geometry',)
        for model in modes:
            fit, fit_error = None, None
            if model.startswith('jmarti'):
                try:
                    fit = fit_jmarti(grid, line, geometry=model == 'jmarti_geometry')
                except (ValueError, np.linalg.LinAlgError, FloatingPointError) as error:
                    fit_error = str(error)
            steps = (None,) if model == 'pi_continuous' else args.steps
            for step in steps:
                row = dict(case=case, model=model, step_s=step, frequency_hz=grid.fBase)
                try:
                    if fit_error is not None:
                        raise ValueError(fit_error)
                    if model.startswith('pi_'):
                        actual = pi_emt_admittance(grid, line, step)
                    elif model == 'bergeron':
                        block = get_bergeron_line_emt_template(grid.var_factory).block
                        runtime = BergeronHistoryRuntime(line, block, step, grid.Sbase, grid.fBase)
                        actual = runtime.get_terminal_admittance(grid.fBase)
                    else:
                        block = get_jmarti_line_emt_template(grid.var_factory).block
                        set_jmarti_line_fit_bundle(line, fit)
                        runtime = JMartiHistoryRuntime(line, block, step)
                        actual = jmarti_admittance(runtime, grid.fBase)
                    key = f'{case}_{model}_{step}'
                    matrices[key] = actual
                    row.update(status='evaluated', matrix_key=key,
                               phase_comparison=difference(actual, phase_reference, args.tolerance),
                               balanced_comparison=difference(positive_sequence(actual), balanced_reference, args.tolerance))
                except (ValueError, np.linalg.LinAlgError, FloatingPointError) as error:
                    row.update(status='error', error=str(error))
                rows.append(row)
    return rows, matrices


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--steps', type=float, nargs='+', default=[1e-5, 5e-6])
    parser.add_argument('--tolerance', type=float, default=1e-5, help='Relative Frobenius admittance error, not waveform error')
    parser.add_argument('--output', type=Path, default=Path(__file__).parent / 'results_line_admittances')
    args = parser.parse_args()
    if args.tolerance <= 0 or any(step <= 0 or step >= .01 for step in args.steps):
        parser.error('Use a positive tolerance and steps strictly between zero and 10 ms')
    rows, matrices = audit(args)
    args.output.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.output / 'matrices.npz', **matrices)
    report = dict(port_order=['from_A', 'from_B', 'from_C', 'to_A', 'to_B', 'to_C'],
                  current_sign='entering line at both ends', relative_tolerance=args.tolerance, results=rows)
    (args.output / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
    lines = ['# Static versus EMT terminal admittances', '',
             '50 Hz, 100 MVA base; full 6×6 ABC terminal matrices. Both currents enter the line.', '',
             f'Coincidence threshold: relative Frobenius error ≤ {args.tolerance:g}. This is not a time-series tolerance.', '',
             '| Case | EMT model | Step (us) | PF3 mismatch (%) | Balanced PF mismatch (%) | PF3 / balanced match |',
             '| --- | --- | ---: | ---: | ---: | --- |']
    labels, values = [], []
    for row in rows:
        step_text = 'continuous' if row['step_s'] is None else f"{row['step_s'] * 1e6:g}"
        if row['status'] == 'evaluated':
            phase, balanced = row['phase_comparison'], row['balanced_comparison']
            phase_percent = phase['relative_frobenius_error'] * 100
            balanced_percent = balanced['relative_frobenius_error'] * 100
            status = f"{phase['coincides_within_tolerance']} / {balanced['coincides_within_tolerance']}"
            lines.append(f"| {row['case']} | {row['model']} | {step_text} | {phase_percent:.6g} | {balanced_percent:.6g} | {status} |")
            labels.append(f"{row['case']} / {row['model']} / {step_text}")
            values.append(max(phase['relative_frobenius_error'], 1e-16))
        else:
            lines.append(f"| {row['case']} | {row['model']} | {step_text} | ERROR | ERROR | {row['error']} |")
    lines += ['', 'PI uses the engine R/L/C/G parameter mapping and its terminal equations, with zero numerical damping.',
              'The discrete PI result assumes trapezoidal integration. Bergeron and JMarti include their implemented delays and filters.',
              'JMarti nominal RLGC and geometry fitting are separate cases. Fitting errors are reported, never counted as matches.',
              'Tower balanced results compare only the positive-sequence projection; that projection cannot validate phase coupling.',
              'This audit tests operator agreement, not passivity, physical correctness or initialization trajectories.',
              'matrices.npz stores every evaluated complex EMT matrix and both static references.']
    (args.output / 'README.md').write_text('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    figure, axis = plt.subplots(figsize=(12, 8), constrained_layout=True)
    axis.barh(labels, values)
    axis.set_xscale('log')
    axis.axvline(args.tolerance, color='red', linestyle='--', label='Comparison tolerance')
    axis.set(xlabel='Relative Frobenius error against PF3 terminal matrix', title='Static PF versus EMT at 50 Hz')
    axis.invert_yaxis()
    axis.legend()
    figure.savefig(args.output / 'comparison.png', dpi=150)
    plt.close(figure)


if __name__ == '__main__':
    main()
