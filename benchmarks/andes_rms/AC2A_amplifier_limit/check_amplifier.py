"""Compare built CGMES AC2A amplifier limit placements."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.exc_ac2a import build_exc_a_c2_a_template, ExcAC2AParameters
from VeraGridEngine.Templates.Rms.excitation_systems.exc_ieee_ac2a import build_exc_i_e_e_e_a_c2_a_template, ExcIEEEAC2AParameters
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep lead-lag output at zero amplifier state for matched nominal settings.

    :return: None.
    """
    plt.switch_backend('Agg')
    first: Block = build_exc_a_c2_a_template(VarFactory(), parameters=ExcAC2AParameters(
        ka=20.0, ta=1.0, vamin=-1.0, vamax=1.0,
    )).block
    second: Block = build_exc_i_e_e_e_a_c2_a_template(VarFactory(), parameters=ExcIEEEAC2AParameters(
        ka=20.0, ta=1.0, vamin=-1.0, vamax=1.0, vrmin=-100.0, vrmax=100.0,
    )).block
    first_eq: Expr = next(e for v, e in zip(first.state_vars, first.state_eqs) if v.name.startswith('AmplifierPu_'))
    second_eq: Expr = next(e for v, e in zip(second.state_vars, second.state_eqs) if v.name.startswith('RegulatorPu_'))
    input_eq: Expr = next(e for e in second.algebraic_eqs
                          if any(v.name.startswith('AmplifierInputPu_') for v in e.get_vars()))
    one: dict[str, Var] = dict((v.name.rsplit('_ExcAC2A', 1)[0], v) for v in first_eq.get_vars())
    two: dict[str, Var] = dict()
    for equation in (second_eq, input_eq):
        for variable in equation.get_vars():
            two[variable.name.rsplit('_ExcIEEEAC2A', 1)[0]] = variable
    one_values: dict[int, float] = dict((v.uid, 0.0) for v in one.values())
    two_values: dict[int, float] = dict((v.uid, 0.0) for v in two.values())
    for name, value in dict([('KA', 20.0), ('TA', 1.0), ('VAMIN', -1.0), ('VAMAX', 1.0)]).items():
        one_values[one[name].uid] = value
        two_values[two[name].uid] = value
    two_values[two['VRMIN'].uid] = -100.0
    two_values[two['VRMAX'].uid] = 100.0
    inputs: np.ndarray = np.linspace(-2.0, 2.0, 201)
    first_rate: np.ndarray = np.empty_like(inputs)
    second_rate: np.ndarray = np.empty_like(inputs)
    for index in range(inputs.size):
        one_values[one['LeadLagPu'].uid] = float(inputs[index])
        two_values[two['LeadLagPu'].uid] = float(inputs[index])
        two_values[two['AmplifierInputPu'].uid] = 0.0
        bounded: float = -float(input_eq.eval_uid(two_values))
        two_values[two['AmplifierInputPu'].uid] = bounded
        first_rate[index] = float(first_eq.eval_uid(one_values))
        second_rate[index] = float(second_eq.eval_uid(two_values))
    assert np.allclose(first_rate, 20.0 * inputs)
    assert np.allclose(second_rate, 20.0 * np.clip(inputs, -1.0, 1.0))
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(lead_lag_output=inputs, exc_ac2a_amplifier_rate=first_rate,
                      exc_ieee_ac2a_regulator_rate=second_rate)).to_csv(destination / 'amplifier_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(inputs, first_rate, label='ExcAC2A built amplifier derivative')
    axes.plot(inputs, second_rate, label='ExcIEEEAC2A built regulator derivative')
    axes.set(xlabel='Lead-lag output', ylabel='Derivative at state zero',
             title='CGMES AC2A variants with equal KA, TA and VA bounds')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'amplifier_sweep.png', dpi=160)
    plt.close(figure)
    print('At input 2:', first_rate[-1], second_rate[-1])


if __name__ == '__main__':
    main()
else:
    pass
