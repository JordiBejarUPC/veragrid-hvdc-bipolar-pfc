"""Compare ESST1A field feedback on both sides of an output limit."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.esst1a import build_esst1a_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Compare actual feedback equations at prescribed limiter values.

    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parents[3]
    system: Any = andes.load(str(root / 'benchmarks/andes_rms/Kundur/kundur_ieee_no_shunt.json'),
                             default_config=True, setup=False, autogen_stale=False)
    system.add('ESST1A', dict(idx='ex', syn=1))
    assert bool(system.setup())
    assert bool(system.PFlow.run())
    system.TDS.init()
    model: Any = system.ESST1A
    model.KF.v[:] = 1.0
    model.TF.v[:] = 1.0
    model.WF_x.v[:] = 0.5
    model.WF_y.v[:] = 0.0
    model.UEL3.v[:] = -10.0
    model.OEL.v[:] = 10.0
    model.efdu.v[:] = 1.0
    model.efdl.v[:] = -1.0
    model.vout.v[:] = 0.0
    # Select the interior UEL/OEL gate branches explicitly for the sweep.
    model.HVG_lt.z0[:] = 0.0
    model.HVG_lt.z1[:] = 1.0
    model.LVG_lt.z0[:] = 0.0
    model.LVG_lt.z1[:] = 1.0
    block: Block = build_esst1a_template(VarFactory()).block
    variables: dict[str, Var] = dict((var.name, var) for var in
                                    block.algebraic_vars + block.state_vars + block.in_vars + list(block.event_dict))
    values: dict[int, float] = dict((var.uid, float(const.value)) for var, const in block.event_dict.items())
    values[variables['KF_ESST1A'].uid] = 1.0
    values[variables['TF_ESST1A'].uid] = 1.0
    values[variables['FeedbackPuMemory_ESST1A'].uid] = 0.5
    values[variables['FeedbackPu_ESST1A'].uid] = 0.0
    values[variables['EfdPu_ESST1A'].uid] = 0.0
    values[variables['VRMAX_ESST1A'].uid] = 1.0
    values[variables['VRMIN_ESST1A'].uid] = -1.0
    values[variables['KC_ESST1A'].uid] = 0.0
    values[variables['VtPu_ESST1A'].uid] = 1.0
    values[variables['IfdPu_ESST1A'].uid] = 0.0
    values[variables['OelPu_ESST1A'].uid] = 10.0
    feedback_eq: Expr = next(eq for eq in block.algebraic_eqs if variables['FeedbackPu_ESST1A'] in eq.get_vars())
    field_eq: Expr = next(eq for eq in block.algebraic_eqs if variables['EfdPu_ESST1A'] in eq.get_vars()
                          and variables['PreMaximumPu_ESST1A'] in eq.get_vars())
    inputs: np.ndarray = np.linspace(0.0, 2.0, 101)
    andes_feedback: np.ndarray = np.empty_like(inputs)
    veragrid_feedback: np.ndarray = np.empty_like(inputs)
    andes_field: np.ndarray = np.empty_like(inputs)
    veragrid_field: np.ndarray = np.empty_like(inputs)
    for sample in range(inputs.size):
        model.vas.v[:] = inputs[sample]
        model.vol_x.v[:] = inputs[sample]
        model.vol_lim.check_var()
        model.vout.e[:] = 0.0
        model.WF_y.e[:] = 0.0
        model.g_update()
        andes_field[sample] = float(model.vout.e[0])
        andes_feedback[sample] = float(model.WF_y.e[0] / model.TF.v[0])
        values[variables['EfdPu_ESST1A'].uid] = 0.0
        values[variables['PreMaximumPu_ESST1A'].uid] = float(inputs[sample])
        veragrid_field[sample] = -float(field_eq.eval_uid(values))
        values[variables['EfdPu_ESST1A'].uid] = veragrid_field[sample]
        veragrid_feedback[sample] = -float(feedback_eq.eval_uid(values))
    assert np.allclose(andes_field, np.minimum(inputs, 1.0), atol=1e-12)
    assert np.allclose(veragrid_field, andes_field, atol=1e-12)
    assert np.allclose(andes_feedback, inputs - 0.5, atol=1e-12)
    assert np.allclose(veragrid_feedback, np.minimum(inputs, 1.0) - 0.5, atol=1e-12)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(prelimit=inputs, andes_field=andes_field, veragrid_field=veragrid_field, andes_feedback=andes_feedback,
                      veragrid_feedback=veragrid_feedback)).to_csv(destination / 'feedback_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(inputs, andes_feedback, label='ANDES pre-limit feedback')
    axes.plot(inputs, veragrid_feedback, label='VeraGrid delivered-field feedback')
    axes.set(xlabel='Pre-limit signal (pu)', ylabel='Feedback (pu)', title='ESST1A feedback at field output limit')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'feedback_sweep.png', dpi=160)
    plt.close(figure)

    # Recompute the moving bounds from voltage and field current in both models.
    model.VRMAX.v[:] = 1.5
    model.VRMIN.v[:] = -0.5
    model.KC.v[:] = 0.2
    model.vd.v[:] = 0.9
    model.vq.v[:] = 0.0
    model.vol_x.v[:] = 1.2
    model.vas.v[:] = 1.2
    values[variables['VRMAX_ESST1A'].uid] = 1.5
    values[variables['VRMIN_ESST1A'].uid] = -0.5
    values[variables['KC_ESST1A'].uid] = 0.2
    values[variables['VtPu_ESST1A'].uid] = 0.9
    values[variables['PreMaximumPu_ESST1A'].uid] = 1.2
    currents: np.ndarray = np.linspace(0.0, 2.0, 101)
    andes_upper: np.ndarray = np.empty_like(currents)
    andes_lower: np.ndarray = np.empty_like(currents)
    andes_moving: np.ndarray = np.empty_like(currents)
    veragrid_moving: np.ndarray = np.empty_like(currents)
    for sample in range(currents.size):
        model.XadIfd.v[:] = currents[sample]
        model.s_update_var()
        andes_upper[sample] = float(model.efdu.v[0])
        andes_lower[sample] = float(model.efdl.v[0])
        model.vol_lim.check_var()
        model.vout.e[:] = 0.0
        model.g_update()
        andes_moving[sample] = float(model.vout.e[0])
        values[variables['IfdPu_ESST1A'].uid] = float(currents[sample])
        values[variables['EfdPu_ESST1A'].uid] = 0.0
        veragrid_moving[sample] = -float(field_eq.eval_uid(values))
    assert np.allclose(andes_upper, 1.35 - 0.2 * currents, atol=1e-12)
    assert np.allclose(andes_lower, -0.45, atol=1e-12)
    assert np.allclose(andes_moving, veragrid_moving, atol=1e-12)
    pd.DataFrame(dict(field_current=currents, andes_upper=andes_upper, andes_lower=andes_lower,
                      andes_field=andes_moving, veragrid_field=veragrid_moving)).to_csv(
        destination / 'moving_limit_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(currents, andes_moving, label='ANDES field output')
    axes.plot(currents, veragrid_moving, linestyle='--', label='VeraGrid field output')
    axes.set(xlabel='Field current (pu)', ylabel='Field output (pu)', title='ESST1A moving output limit')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'moving_limit_sweep.png', dpi=160)
    plt.close(figure)

    # Advance each actual washout equation with a prescribed pre-limit pulse.
    times: np.ndarray = np.linspace(0.0, 2.0, 201)
    pulse: np.ndarray = np.where((times >= 0.2) & (times < 1.0), 1.5, 0.5)
    andes_memory: np.ndarray = np.empty_like(times)
    veragrid_memory: np.ndarray = np.empty_like(times)
    andes_dynamic_feedback: np.ndarray = np.empty_like(times)
    veragrid_dynamic_feedback: np.ndarray = np.empty_like(times)
    andes_memory[0] = 0.5
    veragrid_memory[0] = 0.5
    andes_dynamic_feedback[0] = 0.0
    veragrid_dynamic_feedback[0] = 0.0
    values[variables['VRMAX_ESST1A'].uid] = 1.0
    values[variables['VRMIN_ESST1A'].uid] = -1.0
    values[variables['KC_ESST1A'].uid] = 0.0
    values[variables['VtPu_ESST1A'].uid] = 1.0
    values[variables['IfdPu_ESST1A'].uid] = 0.0
    memory_eq: Expr = next(eq for variable, eq in zip(block.state_vars, block.state_eqs)
                           if variable.name == 'FeedbackPuMemory_ESST1A')
    for sample in range(1, times.size):
        model.vas.v[:] = pulse[sample]
        model.WF_x.v[:] = 0.0
        model.WF_x.e[:] = 0.0
        model.f_update()
        andes_intercept: float = float(model.WF_x.e[0] / model.WF_x.t_const.v[0])
        model.WF_x.v[:] = 1.0
        model.WF_x.e[:] = 0.0
        model.f_update()
        andes_slope: float = float(model.WF_x.e[0] / model.WF_x.t_const.v[0]) - andes_intercept
        values[variables['EfdPu_ESST1A'].uid] = 0.0
        values[variables['PreMaximumPu_ESST1A'].uid] = float(pulse[sample])
        values[variables['EfdPu_ESST1A'].uid] = -float(field_eq.eval_uid(values))
        values[variables['FeedbackPuMemory_ESST1A'].uid] = 0.0
        veragrid_intercept: float = float(memory_eq.eval_uid(values))
        values[variables['FeedbackPuMemory_ESST1A'].uid] = 1.0
        veragrid_slope: float = float(memory_eq.eval_uid(values)) - veragrid_intercept
        step: float = float(times[sample] - times[sample - 1])
        andes_memory[sample] = (andes_memory[sample - 1] + step * andes_intercept) / (1.0 - step * andes_slope)
        veragrid_memory[sample] = (veragrid_memory[sample - 1] + step * veragrid_intercept) / (1.0 - step * veragrid_slope)
        model.WF_x.v[:] = andes_memory[sample]
        model.WF_y.e[:] = 0.0
        model.g_update()
        andes_dynamic_feedback[sample] = float(model.WF_y.e[0] / model.TF.v[0])
        values[variables['FeedbackPuMemory_ESST1A'].uid] = veragrid_memory[sample]
        veragrid_dynamic_feedback[sample] = -float(feedback_eq.eval_uid(values))
    assert andes_dynamic_feedback[20] > veragrid_dynamic_feedback[20] > 0.0
    assert np.allclose(andes_dynamic_feedback, pulse - andes_memory, atol=1e-12)
    assert np.allclose(veragrid_dynamic_feedback, np.minimum(pulse, 1.0) - veragrid_memory, atol=1e-12)
    pd.DataFrame(dict(time=times, prelimit=pulse, andes_memory=andes_memory, veragrid_memory=veragrid_memory,
                      andes_feedback=andes_dynamic_feedback, veragrid_feedback=veragrid_dynamic_feedback)).to_csv(
        destination / 'feedback_pulse.csv', index=False)
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    axes[0].plot(times, pulse, label='Prescribed pre-limit signal')
    axes[0].plot(times, np.minimum(pulse, 1.0), linestyle='--', label='Delivered field')
    axes[1].plot(times, andes_dynamic_feedback, label='ANDES feedback')
    axes[1].plot(times, veragrid_dynamic_feedback, label='VeraGrid feedback')
    axes[0].set(ylabel='Signal (pu)', title='ESST1A prescribed clipping pulse')
    axes[1].set(xlabel='Time (s)', ylabel='Feedback (pu)')
    for axis in axes:
        axis.grid(True)
        axis.legend()
    figure.tight_layout()
    figure.savefig(destination / 'feedback_pulse.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
