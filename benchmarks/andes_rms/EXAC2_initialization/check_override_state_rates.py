"""Compare EXAC2 state derivatives with the current-override selector active."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms import build_international_standard_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var
from VeraGridEngine.enumerations import InternationalStandardModel

sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes


def main() -> None:
    """Evaluate all state equations at common prescribed internal values.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    system: Any = andes.load(str(root.parent / 'Kundur/kundur_ieee_no_shunt.json'),
                             default_config=True, setup=False, autogen_stale=False)
    system.add('EXAC2', dict(idx='ex', syn=1, TR=0.2, TB=0.3, TC=0.1, KA=2.0,
                             TA=0.4, TE=0.5, TF=0.6, KF=0.1, VAMAX=10.0, VAMIN=-10.0,
                             VRMAX=10.0, VRMIN=-10.0, KH=2.0, KL=2.0, KB=10.0, VLR=5.0))
    andes.io.json.write(system, str(root / 'andes_catalog_exac2_override_rates.json'), overwrite=True)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.EXAC2
    andes_names: list[str] = ['LG_y', 'LL_x', 'LA_y', 'INT_y', 'WF_x']
    assert set(model.states) == set(andes_names)
    andes_vars: list[Any] = [model.LG_y, model.LL_x, model.LA_y, model.INT_y, model.WF_x]
    block: Block = build_international_standard_template(InternationalStandardModel.EXAC2, VarFactory()).block
    # Classify local variables before making any claims about a connected DAE.
    runtime_uids: set[int] = set(variable.uid for equation in block.state_eqs + block.algebraic_eqs
                                 for variable in equation.get_vars())
    input_uids: set[int] = set(variable.uid for variable in block.in_vars)
    inactive: list[Var] = list(variable for variable in block.algebraic_vars if variable.uid not in runtime_uids)
    assert len(block.state_vars) == 5 and len(block.algebraic_vars) == 19
    assert len(block.algebraic_eqs) == 19 and len(block.in_vars) == 6 and len(inactive) == 0
    assert all(variable.uid not in input_uids for variable in inactive)
    pd.DataFrame(dict(variable=list(variable.name for variable in block.algebraic_vars),
                      external_input=list(variable.uid in input_uids for variable in block.algebraic_vars),
                      used_in_runtime_equations=list(variable.uid in runtime_uids for variable in block.algebraic_vars),
                      has_initial_equation=list(variable in block.init_eqs for variable in block.algebraic_vars))).to_csv(
        root / 'override_local_algebraic_usage.csv', index=False)
    vera_names: list[str] = ['avr_firstOrder_y', 'avr_leadLag_x_scaled_1', 'avr_limitedFirstOrder_I_y',
                             'avr_integrator_y', 'avr_derivative_x']
    state_equations: dict[str, Expr] = dict((variable.name.removesuffix('_EXAC2'), equation)
                                            for variable, equation in zip(block.state_vars, block.state_eqs))
    algebraic_equations: dict[str, Expr] = dict((variable.name.removesuffix('_EXAC2'), equation)
                                                for variable, equation in zip(block.algebraic_vars, block.algebraic_eqs))
    chain: tuple[str, ...] = ('avr_limitedFirstOrder_Gk_y', 'avr_limitedFirstOrder_feedback_y',
                              'avr_limitedFirstOrder_G_y', 'avr_limitedFirstOrder_I_u',
                              'FieldForcingPu', 'avr_feedback1_y')
    equations: list[Expr] = list(state_equations[name] for name in vera_names)
    equations.extend(algebraic_equations[name] for name in chain)
    variables: dict[str, Var] = dict((variable.name.removesuffix('_EXAC2'), variable)
                                     for equation in equations for variable in equation.get_vars())
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    constants: dict[str, float] = dict([
        ('avr_firstOrder_k', 1.0), ('avr_firstOrder_T', 0.2), ('avr_firstOrder_y', 1.0),
        ('avr_leadLag_a_end', 1.0), ('avr_leadLag_a_2', 1.0), ('avr_leadLag_a_1', 0.3),
        ('avr_leadLag_x_scaled_1', 0.08), ('avr_limitedFirstOrder_I_y', 0.3),
        ('avr_limitedFirstOrder_y', 0.3), ('avr_limitedFirstOrder_Gk_k', 2.0),
        ('avr_limitedFirstOrder_G_k', 2.5), ('avr_limitedFirstOrder_I_k', 1.0),
        ('avr_limitedFirstOrder_lim_uMax', 10.0), ('avr_limitedFirstOrder_lim_uMin', -10.0),
        ('avr_integrator_y', 1.0), ('avr_integrator_k', 2.0),
        ('avr_derivative_x', 0.4), ('avr_derivative_T', 0.6), ('avr_derivative_zeroGain', 0.0),
        ('KH', 2.0), ('KL', 2.0), ('KB', 10.0), ('VLR', 0.1),
        ('BridgeVRMAX', 10.0), ('BridgeVRMIN', -10.0),
    ])
    for name, value in constants.items():
        values[variables[name].uid] = value
    model.LG_y.v[:] = 1.0
    model.LL_x.v[:] = 0.08
    model.LA_y.v[:] = 0.3
    model.INT_y.v[:] = 1.0
    model.WF_x.v[:] = 0.4
    assert np.isclose(model.LA_lim.zi[0], 1.0)
    # Prescribe the same post-initialization internal reference in both models.
    model.VLRx.v[:] = 0.1
    inputs: np.ndarray = np.linspace(-0.2, 0.2, 81)
    results: np.ndarray = np.empty((inputs.size, 11))
    selector: np.ndarray = np.empty((inputs.size, 5))
    for index, signal in enumerate(inputs):
        model.v.v[:] = 1.0 + signal / 10.0
        model.vi.v[:] = signal
        model.LL_y.v[:] = 0.2 + signal
        model.VFE.v[:] = 0.5 + signal
        values[variables['avr_UsPu'].uid] = 1.0 + float(signal) / 10.0
        values[variables['avr_feedback_y'].uid] = float(signal)
        values[variables['avr_leadLag_y'].uid] = 0.2 + float(signal)
        values[variables['avr_add3_y'].uid] = 0.5 + float(signal)
        # Give ANDES algebraic selector inputs the same prescribed operating values.
        model.VHA.v[:] = model.LA_y.v - model.KH.v * model.VFE.v
        model.VL.v[:] = model.KL.v * (model.VLRx.v - model.VFE.v)
        model.LVG.lt.check_var()
        model.b_update()
        model.VR_x.v[:] = model.KB.v * np.minimum(model.VHA.v, model.VL.v)
        model.VR.lim.check_var()
        model.b_update()
        model.VHA.e[:] = 0.0
        model.VL.e[:] = 0.0
        model.VR_x.e[:] = 0.0
        model.g_update()
        assert np.max(np.abs([model.VHA.e[0], model.VL.e[0], model.VR_x.e[0]])) < 1e-12
        for name in chain:
            values[variables[name].uid] = 0.0
            values[variables[name].uid] = -float(algebraic_equations[name].eval_uid(values))
        for variable in andes_vars:
            variable.e[:] = 0.0
        model.f_update()
        for state_index, variable in enumerate(andes_vars):
            results[index, 1 + 2 * state_index] = float(variable.e[0] / variable.t_const.v[0])
            results[index, 2 + 2 * state_index] = float(state_equations[vera_names[state_index]].eval_uid(values))
        results[index, 0] = signal
        selector[index, :] = [float(model.VHA.v[0]), float(model.VL.v[0]), float(model.VR_x.v[0]),
                              float(model.VR_y.v[0]), values[variables['FieldForcingPu'].uid]]
    assert np.allclose(results[:, 1::2], results[:, 2::2], atol=1e-12)
    assert np.all(selector[:, 1] < selector[:, 0]) and np.min(selector[:, 3]) <= -10.0
    assert np.allclose(selector[:, 3], selector[:, 4], atol=1e-12)
    pd.DataFrame(selector, columns=['andes_vha', 'andes_vl', 'andes_unlimited_forcing', 'andes_limited_forcing',
                                    'veragrid_limited_forcing']).to_csv(root / 'override_selector_sweep.csv', index=False)
    columns: list[str] = ['prescribed_signal']
    for name in andes_names:
        columns.extend((f'andes_{name}', f'veragrid_{name}'))
    pd.DataFrame(results, columns=columns).to_csv(root / 'override_state_rate_sweep.csv', index=False)
    pd.DataFrame(dict(andes_state=andes_names, veragrid_state=vera_names,
                      max_rate_error=np.max(np.abs(results[:, 1::2] - results[:, 2::2]), axis=0))).to_csv(
        root / 'override_state_rate_metrics.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(figsize=(7, 4))
    for state_index, name in enumerate(andes_names):
        axes.plot(inputs, results[:, 2 + 2 * state_index] - results[:, 1 + 2 * state_index], label=name)
    axes.set(xlabel='Prescribed signal (pu)', ylabel='VeraGrid − ANDES derivative',
             title='EXAC2 mapped state derivative differences')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(root / 'override_state_rate_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
