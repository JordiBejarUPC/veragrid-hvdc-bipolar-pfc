"""Evaluate CGMES ExcIEEEAC7B winding stop with nonlinear saturation."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.exc_ieee_ac7b import ExcIEEEAC7BParameters, build_exc_i_e_e_e_a_c7_b_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate field derivative and equivalent feedback along a field sweep.

    :return: None.
    """
    plt.switch_backend('Agg')
    parameters: ExcIEEEAC7BParameters = ExcIEEEAC7BParameters(
        ke=1.0, vfemax=2.0, kd=0.0, ve1=1.0, seve1=0.1, ve2=2.0, seve2=0.3,
    )
    block: Block = build_exc_i_e_e_e_a_c7_b_template(VarFactory(), parameters=parameters).block
    state_index: int = next(i for i, var in enumerate(block.state_vars) if var.name.startswith('VePu_'))
    state_eq: Expr = block.state_eqs[state_index]
    feedback_var: Var = next(var for var in block.algebraic_vars if var.name.startswith('VfePu_'))
    feedback_eq: Expr = block.algebraic_eqs[block.algebraic_vars.index(feedback_var)]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var)
                                    for group in (state_eq.get_vars(), feedback_eq.get_vars()) for var in group)
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    for variable, initial in block.event_dict.items():
        if variable.uid in values and initial.value is not None:
            values[variable.uid] = float(initial.value)
        else:
            pass
    values[variables['UsPu'].uid] = 1.0
    values[variables['FieldPIPu'].uid] = 1.0
    fields: np.ndarray = np.linspace(1.4, 2.1, 141)
    equivalent: np.ndarray = np.empty_like(fields)
    rates: np.ndarray = np.empty_like(fields)
    for sample in range(fields.size):
        values[variables['VePu'].uid] = float(fields[sample])
        values[variables['VfePu'].uid] = 0.0
        equivalent[sample] = -float(feedback_eq.eval_uid(values))
        values[variables['VfePu'].uid] = float(equivalent[sample])
        rates[sample] = float(state_eq.eval_uid(values))
    index: int = int(np.argmin(np.abs(fields - 1.8)))
    assert equivalent[index] > 2.0 and rates[index] > 0.0
    assert np.allclose(rates[fields >= 2.0], 0.0)
    pd.DataFrame(dict(winding_voltage=fields, equivalent_field=equivalent, field_rate=rates)).to_csv(
        Path(__file__).resolve().parent / 'field_limit_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(2, 1, figsize=(8, 7), sharex=True)
    axes[0].plot(fields, equivalent, label='Built equivalent field')
    axes[0].axhline(2.0, color='black', linestyle=':', label='VFEMAX')
    axes[0].legend()
    axes[1].plot(fields, rates, label='Built winding derivative')
    axes[1].axhline(0.0, color='black', linewidth=0.7)
    axes[1].set(xlabel='Winding voltage (pu)', ylabel='Derivative (pu/s)')
    for axis in axes:
        axis.grid(True)
    figure.tight_layout()
    figure.savefig(Path(__file__).resolve().parent / 'field_limit_sweep.png', dpi=160)
    plt.close(figure)
    print('At winding 1.8, equivalent field:', equivalent[index], 'derivative:', rates[index])


if __name__ == '__main__':
    main()
else:
    pass
