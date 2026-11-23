"""Plot native and imported ElmTr2 voltage-controller trajectories."""

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def main() -> None:
    """Write baseline and fault overlays with their pointwise errors.

    :return: None.
    """
    directory: Path = Path(__file__).resolve().parent
    reference: Path = Path(__file__).resolve().parents[3] / 'src/tests/data/grids/DGS/native_elmtr2_pf2024_20261113'
    figure: plt.Figure
    axes: np.ndarray
    figure, axes = plt.subplots(3, 2, figsize=(12, 9), sharex='col', layout='constrained')
    scenario: str
    for column, scenario in enumerate(('baseline', 'fault')):
        # The native samples and the VeraGrid samples use the same 1 ms time grid.
        native: np.ndarray = np.genfromtxt(reference / ('tap_hv_' + scenario + '.csv'), delimiter=',', names=True)
        local: np.ndarray = np.genfromtxt(directory / ('tap_hv_' + scenario + '_veragrid.csv'), delimiter=',', names=True)
        time: np.ndarray = local['time_s']
        voltage_native: np.ndarray = np.interp(time, native['time_s'], native['voltage_pu'])
        reactive_native: np.ndarray = np.interp(time, native['time_s'], native['q_mvar_consumed'])
        voltage_error: np.ndarray = local['voltage_pu'] - voltage_native
        reactive_error: np.ndarray = local['q_mvar_consumed'] - reactive_native
        # Show both signals and their direct residuals so convergence cannot mask a trajectory mismatch.
        axes[0, column].plot(native['time_s'], native['voltage_pu'], label='PowerFactory', linewidth=2)
        axes[0, column].plot(time, local['voltage_pu'], label='VeraGrid', linestyle='--')
        axes[1, column].plot(native['time_s'], native['q_mvar_consumed'], linewidth=2)
        axes[1, column].plot(time, local['q_mvar_consumed'], linestyle='--')
        axes[2, column].plot(time, voltage_error, label='Voltage (pu)')
        axes[2, column].plot(time, reactive_error, label='Q (MVAr)')
        axes[0, column].set_title('HV tap voltage control: ' + scenario)
        axes[0, column].set_ylabel('Voltage (pu)')
        axes[1, column].set_ylabel('Q consumed (MVAr)')
        axes[2, column].set_ylabel('VeraGrid − PowerFactory')
        axes[2, column].set_xlabel('Time (s)')
        axes[2, column].legend()
        if scenario == 'fault':
            for row in range(3):
                axes[row, column].axvline(.1, color='gray', alpha=.5, linewidth=.8)
                axes[row, column].axvline(.5, color='gray', alpha=.5, linewidth=.8)
        else:
            pass
    axes[0, 0].legend()
    figure.savefig(directory / 'voltage_control_comparison.png', dpi=160)
    plt.close(figure)
    # Compare the controlled Q trajectory and display small residuals directly.
    q_reference: Path = Path(__file__).resolve().parents[3] / 'src/tests/data/grids/DGS/native_elmtr2_pq_pf2024_20261120'
    q_native: np.ndarray = np.genfromtxt(q_reference / 'tap_q_baseline.csv', delimiter=',', names=True)
    q_local: np.ndarray = np.genfromtxt(directory / 'tap_q_veragrid.csv', delimiter=',', names=True)
    q_figure: plt.Figure
    q_axes: np.ndarray
    q_figure, q_axes = plt.subplots(3, 2, figsize=(12, 8), sharex='col', layout='constrained')
    field: str
    label: str
    for row, (field, label) in enumerate((('voltage_pu_bushv', 'HV voltage (pu)'),
                                          ('p_mw_bushv', 'HV active power (MW)'),
                                          ('q_mvar_bushv', 'HV reactive power (MVAr)'))):
        native_aligned: np.ndarray = np.interp(q_local['time_s'], q_native['time_s'], q_native[field])
        q_axes[row, 0].plot(q_native['time_s'], q_native[field], label='PowerFactory', linewidth=2)
        q_axes[row, 0].plot(q_local['time_s'], q_local[field], label='VeraGrid', linestyle='--')
        q_axes[row, 0].set_ylabel(label)
        center: float = float(q_native[field][0])
        half_width: float = .005 if field == 'voltage_pu_bushv' else 1.0
        q_axes[row, 0].set_ylim(center - half_width, center + half_width)
        q_axes[row, 1].plot(q_local['time_s'], q_local[field] - native_aligned)
        q_axes[row, 1].set_ylabel('VeraGrid − PowerFactory')
    q_axes[0, 0].set_title('Q tap control: baseline RMS')
    q_axes[0, 1].set_title('Pointwise error')
    q_axes[0, 0].legend()
    q_axes[2, 0].set_xlabel('Time (s)')
    q_axes[2, 1].set_xlabel('Time (s)')
    q_figure.savefig(directory / 'q_control_comparison.png', dpi=160)
    plt.close(q_figure)
    # The off-target operating point exposes the delayed Q tap transitions.
    step_native: np.ndarray = np.genfromtxt(q_reference / 'tap_q_offtarget.csv', delimiter=',', names=True)
    step_local: np.ndarray = np.genfromtxt(directory / 'tap_q_offtarget_veragrid.csv', delimiter=',', names=True)
    step_figure: plt.Figure
    step_axes: np.ndarray
    step_figure, step_axes = plt.subplots(3, 1, figsize=(11, 8), sharex=True, layout='constrained')
    for row, (field, label) in enumerate((('q_mvar_bushv', 'HV reactive power (MVAr)'),
                                          ('p_mw_bushv', 'HV active power (MW)'),
                                          ('voltage_pu_bushv', 'HV voltage (pu)'))):
        step_axes[row].plot(step_native['time_s'], step_native[field], label='PowerFactory', linewidth=2)
        step_axes[row].plot(step_local['time_s'], step_local[field], label='VeraGrid', linestyle='--')
        step_axes[row].set_ylabel(label)
    step_axes[0].set_title('Q tap control: off-target RMS start and six tap steps')
    step_axes[0].legend()
    step_axes[2].set_xlabel('Time (s)')
    step_figure.savefig(directory / 'q_control_tap_steps.png', dpi=160)
    plt.close(step_figure)
    # A phase-shifting tap on a meshed branch changes active flow measurably.
    phase_reference: dict = json.loads((q_reference / 'phase_manual_reference.json').read_text())
    phase_native: np.ndarray = np.array([float(record['measured'])
                                         for record in phase_reference['manual_sweep']])
    phase_positions: np.ndarray = np.array([int(record['position'])
                                            for record in phase_reference['manual_sweep']])
    phase_local: np.ndarray = np.genfromtxt(directory / 'tap_p_manual_veragrid.csv', delimiter=',', names=True)
    phase_figure: plt.Figure
    phase_axes: np.ndarray
    phase_figure, phase_axes = plt.subplots(2, 1, figsize=(9, 6), sharex=True, layout='constrained')
    phase_axes[0].plot(phase_positions, phase_native, 'o-', label='PowerFactory')
    phase_axes[0].plot(phase_local['tap_position'], phase_local['p_mw_bushv'], 's--', label='VeraGrid')
    phase_axes[0].set_ylabel('HV active power (MW)')
    phase_axes[0].set_title('Phase-shifting ElmTr2: manual tap sweep')
    phase_axes[0].legend()
    phase_axes[1].plot(phase_positions, phase_local['p_mw_bushv'] - phase_native, 'o-')
    phase_axes[1].set_ylabel('VeraGrid − PowerFactory (MW)')
    phase_axes[1].set_xlabel('Native tap position')
    phase_figure.savefig(directory / 'p_phase_manual_comparison.png', dpi=160)
    plt.close(phase_figure)


if __name__ == '__main__':
    main()
else:
    pass
