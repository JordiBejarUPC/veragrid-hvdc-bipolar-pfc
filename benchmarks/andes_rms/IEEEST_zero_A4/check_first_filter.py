"""Check IEEEST's first filter when its second-order coefficient is zero."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Select the audited local ANDES checkout.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.power_system_stabilizers.ieeest import IeeestParameters, build_ieeest_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate the ANDES first-filter constraints and VeraGrid reductions.

    :return: None.
    """
    plt.switch_backend('Agg')
    case: Path = Path(__file__).resolve().parent / 'kundur_ieeest.xlsx'
    trials: np.ndarray = np.linspace(-1.0, 2.0, 121)
    residuals: np.ndarray = np.empty((2, trials.size))
    rates: np.ndarray = np.empty((2, trials.size))
    for branch in range(2):
        system: Any = andes.load(str(case), default_config=True, setup=False, autogen_stale=False)
        system.IEEEST.A1.v[0] = float(branch)
        system.IEEEST.A2.v[0] = 0.0
        system.IEEEST.A3.v[0] = 1.0
        system.IEEEST.A4.v[0] = 0.0
        system.IEEEST.A5.v[0] = 0.0
        system.IEEEST.A6.v[0] = 0.0
        assert bool(system.setup())
        assert bool(system.PFlow.run())
        system.TDS.init()
        model: Any = system.IEEEST
        model.sig.v[:] = 1.0
        model.F1_y.v[:] = 0.0
        assert float(model.F1_x.t_const.v[0]) == 0.0
        # Compare candidate derivative coordinates at the same input and output.
        for sample in range(trials.size):
            model.F1_x.v[:] = trials[sample]
            model.F1_x.e[:] = 0.0
            model.F1_y.e[:] = 0.0
            model.f_update()
            residuals[branch, sample] = float(model.F1_x.e[0])
            rates[branch, sample] = float(model.F1_y.e[0])
    assert np.allclose(residuals[0], 1.0)
    assert np.allclose(residuals[1], 1.0 - trials)
    assert np.allclose(rates[0], trials)
    assert np.allclose(rates[1], trials)
    bypass: Block = build_ieeest_template(VarFactory(), parameters=IeeestParameters(
        filter_coefficients=(0.0, 0.0, 0.0, 0.0, 0.0, 0.0))).block
    assert not any(var.name.startswith('FilterState') for var in bypass.state_vars)
    output_index: int = next(i for i, var in enumerate(bypass.algebraic_vars)
                             if var.name.startswith('FilteredInputPu_'))
    output_eq: Expr = bypass.algebraic_eqs[output_index]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in output_eq.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['SignalPu'].uid] = 1.0
    assert np.isclose(float(output_eq.eval_uid(values)), -1.0)
    values[variables['FilteredInputPu'].uid] = 1.0
    assert np.isclose(float(output_eq.eval_uid(values)), 0.0)
    lag: Block = build_ieeest_template(VarFactory(), parameters=IeeestParameters(
        filter_coefficients=(1.0, 0.0, 0.0, 0.0, 0.0, 0.0))).block
    state_index: int = next(i for i, var in enumerate(lag.state_vars) if var.name.startswith('FilterState0_'))
    derivative: Expr = lag.state_eqs[state_index]
    lag_variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in derivative.get_vars())
    lag_values: dict[int, float] = dict((var.uid, 0.0) for var in lag_variables.values())
    lag_values[lag_variables['A1'].uid] = 1.0
    lag_values[lag_variables['SignalPu'].uid] = 1.0
    assert np.isclose(float(derivative.eval_uid(lag_values)), 1.0)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(candidate_rate=trials, a1_zero_constraint_residual=residuals[0],
                      a1_one_constraint_residual=residuals[1], filter_output_rate=rates[0])).to_csv(
        destination / 'first_filter_constraints.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(trials, residuals[0], label='ANDES A1=0, A2=0')
    axes.plot(trials, residuals[1], label='ANDES A1=1, A2=0')
    axes.axhline(0.0, color='black', linewidth=0.7)
    axes.set(xlabel='Candidate F1 output derivative', ylabel='Zero-mass equation residual',
             title='IEEEST first filter at input 1 and output 0')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'first_filter_constraints.png', dpi=160)
    plt.close(figure)
    print('A1=0 residual is 1 for all candidate derivatives; A1=1 is consistent at rate 1.')


if __name__ == '__main__':
    main()
else:
    pass
