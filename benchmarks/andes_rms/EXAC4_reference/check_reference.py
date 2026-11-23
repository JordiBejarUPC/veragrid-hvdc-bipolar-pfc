"""Compare EXAC4 live-reference sensitivity in the local implementations."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.exac4 import build_exac4_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate actual input equations with a prescribed live reference.

    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parents[3]
    system: Any = andes.load(str(root / 'benchmarks/andes_rms/Kundur/kundur_ieee_no_shunt.json'),
                             default_config=True, setup=False, autogen_stale=False)
    system.add('EXAC4', dict(idx='ex', syn=1))
    assert bool(system.setup())
    assert bool(system.PFlow.run())
    system.TDS.init()
    model: Any = system.EXAC4
    block: Block = build_exac4_template(VarFactory()).block
    initial_names: tuple[str, str, str] = ('MeasuredPu_EXAC4', 'PhasePuState_EXAC4', 'RegulatorPu_EXAC4')
    andes_names: tuple[str, str, str] = ('LG_y', 'LL_x', 'LR_y')
    init_equations: list[Expr] = list(block.init_eqs[next(var for var in block.state_vars if var.name == name)]
                                      for name in initial_names)
    init_variables: dict[str, Var] = dict((var.name, var) for eq in init_equations for var in eq.get_vars())
    init_values: dict[int, float] = dict((var.uid, 0.0) for var in init_variables.values())
    init_values[init_variables['KA_EXAC4'].uid] = 80.0
    initial_fields: np.ndarray = np.linspace(0.5, 1.5, 101)
    andes_initial: np.ndarray = np.empty((3, initial_fields.size))
    veragrid_initial: np.ndarray = np.empty((3, initial_fields.size))
    model.KA.v[:] = 80.0
    # Evaluate ANDES initialization in dependency order, including its input limiter.
    for sample in range(initial_fields.size):
        model.v.v[:] = 1.03
        model.vf0.v[:] = initial_fields[sample]
        model.vi.v[:] = model.calls.ia['vi'](*model.ia_args['vi'])
        model.l_update_var(0.0)
        model.LL_y.v[:] = model.calls.ia['LL_y'](*model.ia_args['LL_y'])
        for index in range(len(andes_names)):
            andes_initial[index, sample] = float(model.calls.ia[andes_names[index]](*model.ia_args[andes_names[index]])[0])
        init_values[init_variables['Us0Pu_EXAC4'].uid] = 1.03
        init_values[init_variables['Efd0Pu_EXAC4'].uid] = float(initial_fields[sample])
        for index in range(len(init_equations)):
            veragrid_initial[index, sample] = float(init_equations[index].eval_uid(init_values))
    assert np.allclose(andes_initial, veragrid_initial, atol=1e-12, rtol=0.0)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(field_initial=initial_fields, andes_sensing=andes_initial[0], veragrid_sensing=veragrid_initial[0],
                      andes_phase_state=andes_initial[1], veragrid_phase_state=veragrid_initial[1],
                      andes_regulator=andes_initial[2], veragrid_regulator=veragrid_initial[2])).to_csv(
        destination / 'initial_state_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(initial_fields, andes_initial[1], label='ANDES lead-lag state')
    axes.plot(initial_fields, veragrid_initial[1], linestyle='--', label='VeraGrid phase state')
    axes.set(xlabel='Initial field voltage (pu)', ylabel='Initial phase state (pu)', title='EXAC4 initialization')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'initial_state_sweep.png', dpi=160)
    plt.close(figure)

    # Probe requests above the input-limited equilibrium capability.
    model.VIMIN.v[:] = -0.1
    model.VIMAX.v[:] = 0.1
    limiting_fields: np.ndarray = np.linspace(0.0, 12.0, 121)
    andes_limited_phase: np.ndarray = np.empty_like(limiting_fields)
    andes_limited_regulator: np.ndarray = np.empty_like(limiting_fields)
    veragrid_phase_initial: np.ndarray = np.empty_like(limiting_fields)
    veragrid_regulator_initial: np.ndarray = np.empty_like(limiting_fields)
    for sample in range(limiting_fields.size):
        model.vf0.v[:] = limiting_fields[sample]
        model.vi.v[:] = model.calls.ia['vi'](*model.ia_args['vi'])
        model.l_update_var(0.0)
        model.LL_y.v[:] = model.calls.ia['LL_y'](*model.ia_args['LL_y'])
        andes_limited_phase[sample] = float(model.calls.ia['LL_x'](*model.ia_args['LL_x'])[0])
        andes_limited_regulator[sample] = float(model.calls.ia['LR_y'](*model.ia_args['LR_y'])[0])
        init_values[init_variables['Efd0Pu_EXAC4'].uid] = float(limiting_fields[sample])
        veragrid_phase_initial[sample] = float(init_equations[1].eval_uid(init_values))
        veragrid_regulator_initial[sample] = float(init_equations[2].eval_uid(init_values))
    assert np.allclose(andes_limited_phase, np.minimum(limiting_fields / 80.0, 0.1), atol=1e-12)
    assert np.allclose(andes_limited_regulator, np.minimum(limiting_fields, 8.0), atol=1e-12)
    assert np.allclose(veragrid_regulator_initial, limiting_fields, atol=1e-12)
    pd.DataFrame(dict(requested_initial_field=limiting_fields, andes_phase_state=andes_limited_phase,
                      veragrid_phase_state=veragrid_phase_initial, andes_regulator=andes_limited_regulator,
                      veragrid_regulator=veragrid_regulator_initial)).to_csv(
        destination / 'limited_initial_state_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(limiting_fields, andes_limited_regulator, label='ANDES initialized regulator')
    axes.plot(limiting_fields, veragrid_regulator_initial, linestyle='--', label='VeraGrid initialized regulator')
    axes.set(xlabel='Requested initial field voltage (pu)', ylabel='Initialized regulator (pu)',
             title='EXAC4 initialization above input-limited capability')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'limited_initial_state_sweep.png', dpi=160)
    plt.close(figure)
    model.vref0.v[:] = 1.0
    model.LG_y.v[:] = 1.0
    model.vi.v[:] = 0.0
    assert 'vref' not in model.algebs
    variables: dict[str, Var] = dict((var.name, var) for var in
                                    block.algebraic_vars + block.state_vars + block.in_vars + list(block.event_dict))
    values: dict[int, float] = dict((var.uid, float(const.value)) for var, const in block.event_dict.items())
    values[variables['MeasuredPu_EXAC4'].uid] = 1.0
    values[variables['VsPu_EXAC4'].uid] = 0.0
    values[variables['UelPu_EXAC4'].uid] = 0.0
    values[variables['LimitedErrorPu_EXAC4'].uid] = 0.0
    values[variables['VIMIN_EXAC4'].uid] = -1.0
    values[variables['VIMAX_EXAC4'].uid] = 1.0
    equation: Expr = next(eq for eq in block.algebraic_eqs
                          if variables['LimitedErrorPu_EXAC4'] in eq.get_vars())
    references: np.ndarray = np.linspace(0.9, 1.1, 101)
    andes_error: np.ndarray = np.empty_like(references)
    veragrid_error: np.ndarray = np.empty_like(references)
    # ANDES has no live vref variable; hold its stored reference and sensing fixed.
    for sample in range(references.size):
        model.vi.e[:] = 0.0
        model.g_update()
        andes_error[sample] = float(model.vi.e[0])
        values[variables['UsRefPu_EXAC4'].uid] = float(references[sample])
        veragrid_error[sample] = -float(equation.eval_uid(values))
    assert np.allclose(andes_error, 0.0, atol=1e-12)
    assert np.allclose(veragrid_error, references - 1.0, atol=1e-12)
    pd.DataFrame(dict(live_reference=references, andes_error=andes_error,
                      veragrid_limited_error=veragrid_error)).to_csv(destination / 'reference_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(references, andes_error, label='ANDES: fixed stored reference')
    axes.plot(references, veragrid_error, label='VeraGrid limited input equation')
    axes.set(xlabel='VeraGrid live reference (pu)', ylabel='Input error (pu)', title='EXAC4 reference input')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'reference_sweep.png', dpi=160)
    plt.close(figure)

    # Match ANDES LL_x with VeraGrid's low-pass lead-lag memory state.
    model.VIMIN.v[:] = -1.0
    model.VIMAX.v[:] = 1.0
    model.TC.v[:] = 0.1
    model.TB.v[:] = 0.2
    model.TR.v[:] = 0.1
    model.v.v[:] = 1.05
    model.LG_y.v[:] = 1.0
    model.LL_x.v[:] = 0.2
    model.LL_y.v[:] = 0.0
    values[variables['UsPu_EXAC4'].uid] = 1.05
    values[variables['TR_EXAC4'].uid] = 0.1
    values[variables['TC_EXAC4'].uid] = 0.1
    values[variables['TB_EXAC4'].uid] = 0.2
    values[variables['PhasePuState_EXAC4'].uid] = 0.2
    values[variables['PhasePu_EXAC4'].uid] = 0.0
    sense_eq: Expr = next(eq for variable, eq in zip(block.state_vars, block.state_eqs)
                          if variable.name == 'MeasuredPu_EXAC4')
    phase_state_eq: Expr = next(eq for variable, eq in zip(block.state_vars, block.state_eqs)
                                if variable.name == 'PhasePuState_EXAC4')
    phase_output_eq: Expr = next(eq for eq in block.algebraic_eqs if variables['PhasePu_EXAC4'] in eq.get_vars())
    inputs: np.ndarray = np.linspace(-2.0, 2.0, 161)
    andes_phase: np.ndarray = np.empty_like(inputs)
    veragrid_phase: np.ndarray = np.empty_like(inputs)
    andes_phase_rate: np.ndarray = np.empty_like(inputs)
    veragrid_phase_rate: np.ndarray = np.empty_like(inputs)
    for sample in range(inputs.size):
        model.vi.v[:] = inputs[sample]
        model.l_update_var(0.0)
        model.LG_y.e[:] = 0.0
        model.LL_x.e[:] = 0.0
        model.LL_y.e[:] = 0.0
        model.f_update()
        model.g_update()
        andes_phase[sample] = float(model.LL_y.e[0] / model.TB.v[0])
        andes_phase_rate[sample] = float(model.LL_x.e[0] / model.LL_x.t_const.v[0])
        values[variables['UsRefPu_EXAC4'].uid] = 1.0 + float(inputs[sample])
        values[variables['LimitedErrorPu_EXAC4'].uid] = 0.0
        values[variables['LimitedErrorPu_EXAC4'].uid] = -float(equation.eval_uid(values))
        assert np.isclose(values[variables['LimitedErrorPu_EXAC4'].uid], np.clip(inputs[sample], -1.0, 1.0))
        veragrid_phase[sample] = -float(phase_output_eq.eval_uid(values))
        veragrid_phase_rate[sample] = float(phase_state_eq.eval_uid(values))
    assert np.allclose(andes_phase, veragrid_phase, atol=1e-12)
    assert np.allclose(andes_phase_rate, veragrid_phase_rate, atol=1e-12)
    assert np.isclose(float(model.LG_y.e[0] / model.LG_y.t_const.v[0]), float(sense_eq.eval_uid(values)))
    pd.DataFrame(dict(input_error=inputs, andes_phase=andes_phase, veragrid_phase=veragrid_phase,
                      andes_phase_rate=andes_phase_rate, veragrid_phase_rate=veragrid_phase_rate)).to_csv(
        destination / 'phase_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(inputs, andes_phase, label='ANDES lead-lag output')
    axes.plot(inputs, veragrid_phase, linestyle='--', label='VeraGrid lead-lag output')
    axes.set(xlabel='Unclipped input error (pu)', ylabel='Phase output (pu)', title='EXAC4 input and lead-lag')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'phase_sweep.png', dpi=160)
    plt.close(figure)

    # Compare the bridge output on both sides of both current-dependent limits.
    model.VRMIN.v[:] = -1.0
    model.VRMAX.v[:] = 1.0
    model.KC.v[:] = 0.5
    model.XadIfd.v[:] = 0.4
    model.vfmin.v[:] = -1.2
    model.vfmax.v[:] = 0.8
    model.vout.v[:] = 0.0
    model.vfmin.e[:] = 0.0
    model.vfmax.e[:] = 0.0
    model.g_update()
    assert abs(float(model.vfmin.e[0])) < 1e-12
    assert abs(float(model.vfmax.e[0])) < 1e-12
    values[variables['VRMIN_EXAC4'].uid] = -1.0
    values[variables['VRMAX_EXAC4'].uid] = 1.0
    values[variables['KC_EXAC4'].uid] = 0.5
    values[variables['IfdPu_EXAC4'].uid] = 0.4
    values[variables['EfdPu_EXAC4'].uid] = 0.0
    values[variables['PhasePu_EXAC4'].uid] = 0.3
    values[variables['KA_EXAC4'].uid] = 2.0
    values[variables['TA_EXAC4'].uid] = 0.5
    model.LL_y.v[:] = 0.3
    model.KA.v[:] = 2.0
    model.TA.v[:] = 0.5
    output_eq: Expr = next(eq for eq in block.algebraic_eqs if variables['EfdPu_EXAC4'] in eq.get_vars())
    regulator_eq: Expr = next(eq for variable, eq in zip(block.state_vars, block.state_eqs)
                              if variable.name == 'RegulatorPu_EXAC4')
    regulators: np.ndarray = np.linspace(-2.0, 2.0, 161)
    andes_field: np.ndarray = np.empty_like(regulators)
    veragrid_field: np.ndarray = np.empty_like(regulators)
    andes_rate: np.ndarray = np.empty_like(regulators)
    veragrid_rate: np.ndarray = np.empty_like(regulators)
    for sample in range(regulators.size):
        model.LR_y.v[:] = regulators[sample]
        model.l_update_var(0.0)
        model.vout.e[:] = 0.0
        model.g_update()
        andes_field[sample] = float(model.vout.e[0])
        model.LR_y.e[:] = 0.0
        model.f_update()
        andes_rate[sample] = float(model.LR_y.e[0] / model.LR_y.t_const.v[0])
        values[variables['RegulatorPu_EXAC4'].uid] = float(regulators[sample])
        veragrid_field[sample] = -float(output_eq.eval_uid(values))
        veragrid_rate[sample] = float(regulator_eq.eval_uid(values))
    assert np.allclose(andes_field, np.clip(regulators, -1.2, 0.8), atol=1e-12)
    assert np.allclose(veragrid_field, andes_field, atol=1e-12)
    assert np.allclose(andes_rate, (0.6 - regulators) / 0.5, atol=1e-12)
    assert np.allclose(veragrid_rate, andes_rate, atol=1e-12)
    pd.DataFrame(dict(regulator=regulators, andes_field=andes_field, veragrid_field=veragrid_field,
                      andes_regulator_rate=andes_rate, veragrid_regulator_rate=veragrid_rate)).to_csv(
        destination / 'output_limit_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(regulators, andes_field, label='ANDES field output')
    axes.plot(regulators, veragrid_field, linestyle='--', label='VeraGrid field output')
    axes.set(xlabel='Regulator output (pu)', ylabel='Field output (pu)', title='EXAC4 current-dependent output limits')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'output_limit_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
