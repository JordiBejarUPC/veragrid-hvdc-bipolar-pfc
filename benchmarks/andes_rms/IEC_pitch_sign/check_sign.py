"""Evaluate the IEC pitch power-integrator sign against ANDES WTPTA1's input."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.wind_generation.wind_cont_pitch_angle_iec import build_wind_cont_pitch_angle_i_e_c_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Save a prescribed-input sweep of the built integral derivative.

    :return: None.
    """
    plt.switch_backend('Agg')
    block: Block = build_wind_cont_pitch_angle_i_e_c_template(
        VarFactory(), dthetamax=10.0, dthetamin=-10.0, kic=1.0,
        thetamax=100.0, thetamin=-100.0, ttheta=0.0,
    ).block
    index: int = next(position for position, variable in enumerate(block.state_vars)
                      if variable.name.startswith('PowerPitchIntegralDeg_'))
    derivative: Expr = block.state_eqs[index]
    variables: dict[str, Var] = dict((variable.name.rsplit('_', 1)[0], variable)
                                     for variable in derivative.get_vars())
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    settings: dict[str, float] = dict([
        ('WindContPitchAngleIEC.kic', 1.0), ('WindContPitchAngleIEC.thetamax', 100.0),
        ('WindContPitchAngleIEC.thetamin', -100.0), ('PwtRefPu', 0.5),
        ('OmegaRefPu', 1.0), ('OmegaWtrPu', 1.0),
    ])
    for name, variable in variables.items():
        if name in settings:
            values[variable.uid] = settings[name]
        else:
            pass
    orders: np.ndarray = np.linspace(0.2, 0.8, 121)
    actual: np.ndarray = np.empty_like(orders)
    for sample in range(orders.size):
        values[variables['PordPu'].uid] = float(orders[sample])
        actual[sample] = float(derivative.eval_uid(values))
    andes_input: np.ndarray = orders - 0.5
    assert np.allclose(actual, -andes_input)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(power_order_pu=orders, iec_integral_rate=actual,
                      andes_power_error=andes_input)).to_csv(
        destination / 'pitch_sign_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(orders, actual, label='VeraGrid IEC actual integral derivative')
    axes.plot(orders, andes_input, label='ANDES WTPTA1 power-error expression')
    axes.axhline(0.0, color='black', linewidth=0.7)
    axes.set(xlabel='Power order (pu)', ylabel='Signal / derivative',
             title='Pitch power error with reference 0.5 pu and integral gain 1')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'pitch_sign_sweep.png', dpi=160)
    plt.close(figure)
    print('At Pord 0.8:', actual[-1], andes_input[-1])


if __name__ == '__main__':
    main()
else:
    pass
