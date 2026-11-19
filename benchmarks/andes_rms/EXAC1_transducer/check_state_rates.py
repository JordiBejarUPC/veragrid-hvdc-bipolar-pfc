"""Compare all five EXAC1 state derivatives under prescribed inputs."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.exac1 import build_exac1_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var

sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes


def main() -> None:
    """Evaluate all state equations at common prescribed internal values.

    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    system: Any = andes.load(str(root.parent / 'Kundur/kundur_ieee_no_shunt.json'),
                             default_config=True, setup=False, autogen_stale=False)
    system.add('EXAC1', dict(idx='ex', syn=1, TR=0.2, TB=0.3, TC=0.1, KA=2.0,
                             TA=0.4, TE=0.5, TF=0.6, KF=0.1, VRMAX=10.0, VRMIN=-10.0))
    andes.io.json.write(system, str(root / 'andes_exac1_rates.json'), overwrite=True)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.EXAC1
    andes_names: list[str] = ['LG_y', 'LL_x', 'LA_y', 'INT_y', 'WF_x']
    assert set(model.states) == set(andes_names)
    andes_vars: list[Any] = [model.LG_y, model.LL_x, model.LA_y, model.INT_y, model.WF_x]
    block: Block = build_exac1_template(VarFactory()).block
    # Classify local variables before making any claims about a connected DAE.
    runtime_uids: set[int] = set(variable.uid for equation in block.state_eqs + block.algebraic_eqs
                                 for variable in equation.get_vars())
    input_uids: set[int] = set(variable.uid for variable in block.in_vars)
    inactive: list[Var] = list(variable for variable in block.algebraic_vars if variable.uid not in runtime_uids)
    assert len(block.state_vars) == 5 and len(block.algebraic_vars) == 33
    assert len(block.algebraic_eqs) == 18 and len(block.in_vars) == 6 and len(inactive) == 9
    assert all(variable.uid not in input_uids for variable in inactive)
    pd.DataFrame(dict(variable=list(variable.name for variable in block.algebraic_vars),
                      external_input=list(variable.uid in input_uids for variable in block.algebraic_vars),
                      used_in_runtime_equations=list(variable.uid in runtime_uids for variable in block.algebraic_vars),
                      has_initial_equation=list(variable in block.init_eqs for variable in block.algebraic_vars))).to_csv(
        root / 'local_algebraic_usage.csv', index=False)
    vera_names: list[str] = ['avr.firstOrder.y', 'avr.leadLag.x_scaled[1]', 'avr.limitedFirstOrder.I.y',
                             'avr.integrator.y', 'avr.derivative.x']
    state_equations: dict[str, Expr] = dict((variable.name.removesuffix('_ExAc1'), equation)
                                            for variable, equation in zip(block.state_vars, block.state_eqs))
    algebraic_equations: dict[str, Expr] = dict((variable.name.removesuffix('_ExAc1'), equation)
                                                for variable, equation in zip(block.algebraic_vars, block.algebraic_eqs))
    chain: tuple[str, ...] = ('avr.limitedFirstOrder.Gk.y', 'avr.limitedFirstOrder.feedback.y',
                              'avr.limitedFirstOrder.G.y', 'avr.limitedFirstOrder.I.u')
    equations: list[Expr] = list(state_equations[name] for name in vera_names)
    equations.extend(algebraic_equations[name] for name in chain)
    variables: dict[str, Var] = dict((variable.name.removesuffix('_ExAc1'), variable)
                                     for equation in equations for variable in equation.get_vars())
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    constants: dict[str, float] = dict([
        ('avr.firstOrder.k', 1.0), ('avr.firstOrder.T', 0.2), ('avr.firstOrder.y', 1.0),
        ('avr.leadLag.a_end', 1.0), ('avr.leadLag.a[2]', 1.0), ('avr.leadLag.a[1]', 0.3),
        ('avr.leadLag.x_scaled[1]', 0.08), ('avr.limitedFirstOrder.I.y', 0.3),
        ('avr.limitedFirstOrder.y', 0.3), ('avr.limitedFirstOrder.Gk.k', 2.0),
        ('avr.limitedFirstOrder.G.k', 2.5), ('avr.limitedFirstOrder.I.k', 1.0),
        ('avr.limitedFirstOrder.lim.uMax', 10.0), ('avr.limitedFirstOrder.lim.uMin', -10.0),
        ('avr.integrator.y', 1.0), ('avr.integrator.k', 2.0),
        ('avr.derivative.x', 0.4), ('avr.derivative.T', 0.6), ('avr.derivative.zeroGain', 0.0),
    ])
    for name, value in constants.items():
        values[variables[name].uid] = value
    model.LG_y.v[:] = 1.0
    model.LL_x.v[:] = 0.08
    model.LA_y.v[:] = 0.3
    model.INT_y.v[:] = 1.0
    model.WF_x.v[:] = 0.4
    assert np.isclose(model.LA_lim.zi[0], 1.0)
    inputs: np.ndarray = np.linspace(-0.2, 0.2, 81)
    results: np.ndarray = np.empty((inputs.size, 11))
    for index, signal in enumerate(inputs):
        model.v.v[:] = 1.0 + signal / 10.0
        model.vi.v[:] = signal
        model.LL_y.v[:] = 0.2 + signal
        model.VFE.v[:] = 0.5 + signal
        values[variables['avr.UsPu'].uid] = 1.0 + float(signal) / 10.0
        values[variables['avr.feedback.y'].uid] = float(signal)
        values[variables['avr.leadLag.y'].uid] = 0.2 + float(signal)
        values[variables['avr.feedback1.y'].uid] = 0.3 - (0.5 + float(signal))
        values[variables['avr.add3.y'].uid] = 0.5 + float(signal)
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
    assert np.allclose(results[:, 1::2], results[:, 2::2], atol=1e-12)
    columns: list[str] = ['prescribed_signal']
    for name in andes_names:
        columns.extend((f'andes_{name}', f'veragrid_{name}'))
    pd.DataFrame(results, columns=columns).to_csv(root / 'state_rate_sweep.csv', index=False)
    pd.DataFrame(dict(andes_state=andes_names, veragrid_state=vera_names,
                      max_rate_error=np.max(np.abs(results[:, 1::2] - results[:, 2::2]), axis=0))).to_csv(
        root / 'state_rate_metrics.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(figsize=(7, 4))
    for state_index, name in enumerate(andes_names):
        axes.plot(inputs, results[:, 2 + 2 * state_index] - results[:, 1 + 2 * state_index], label=name)
    axes.set(xlabel='Prescribed signal (pu)', ylabel='VeraGrid − ANDES derivative',
             title='EXAC1 mapped state derivative differences')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(root / 'state_rate_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
