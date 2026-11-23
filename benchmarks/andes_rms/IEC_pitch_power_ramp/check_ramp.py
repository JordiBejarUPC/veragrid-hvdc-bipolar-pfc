"""Evaluate the built IEC pitch-power ramp-state derivative."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.wind_generation.wind_pitch_cont_power_iec import build_wind_pitch_cont_power_i_e_c_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Save a prescribed-voltage sweep of the actual ramp equation.

    :return: None.
    """
    plt.switch_backend('Agg')
    # Hold the fault condition active so that the selected target is 0.2 pu.
    block: Block = build_wind_pitch_cont_power_i_e_c_template(
        VarFactory(), dpmax=0.2, dpmin=-0.2, pmin=0.2, pset=1.0,
        uuvrt=0.8, tduwt_curve=((0.0, 0.1), (1.0, 0.1)), initial_power=0.8,
    ).block
    derivative: Expr = next(equation for variable, equation in zip(block.state_vars, block.state_eqs)
                            if variable.name.startswith('WindPitchPowerRampStatePu_'))
    variables: dict[str, Var] = dict((variable.name.rsplit('_WindPitchContPowerIEC', 1)[0], variable)
                                     for variable in derivative.get_vars())
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    settings: dict[str, float] = dict([
        ('FilteredUwtPu', 0.5), ('PinitPu', 0.8), ('WindPitchPowerDelayFlagHold', 1.0),
        ('WindPitchContPowerIEC.dpmax', 0.2), ('WindPitchContPowerIEC.dpmin', -0.2),
        ('WindPitchContPowerIEC.pmin', 0.2), ('WindPitchContPowerIEC.pset', 1.0),
        ('WindPitchContPowerIEC.uuvrt', 0.8),
    ])
    for name, value in settings.items():
        values[variables[name].uid] = value
    states: np.ndarray = np.linspace(0.2, 0.8, 301)
    rates: np.ndarray = np.empty_like(states)
    for index in range(states.size):
        values[variables['WindPitchPowerRampStatePu'].uid] = float(states[index])
        rates[index] = float(derivative.eval_uid(values))
    assert np.allclose(rates, np.clip(0.2 - states, -0.2, 0.2))
    assert np.isclose(rates[50], -0.1)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(ramp_state_pu=states, built_derivative_pu_per_s=rates)).to_csv(
        destination / 'ramp_derivative.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(states, rates, label='Built ramp-state derivative')
    axes.axhline(-0.2, color='black', linestyle='--', label='Downward rate limit')
    axes.set(xlabel='Ramp state (pu)', ylabel='Derivative (pu/s)',
             title='Pitch-power response with fault target 0.2 pu')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'ramp_derivative.png', dpi=160)
    plt.close(figure)
    print('Derivative at state 0.3 pu:', rates[50], 'pu/s')


if __name__ == '__main__':
    main()
else:
    pass
