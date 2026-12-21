"""Compare a built VeraGrid DC exciter's saturation loss with ANDES's fit."""

import math
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use('Agg')
from matplotlib import pyplot as plt

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.exc_ieee_dc1a import ExcIEEEDC1AParameters
from VeraGridEngine.Templates.Rms.excitation_systems.exc_ieee_dc1a import build_exc_i_e_e_e_d_c1_a_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const, Expr, Var


def main() -> None:
    """Evaluate the actual field derivative and the ANDES quadratic equation.

    :return: None.
    """
    # Disable the lower stop and hold regulator forcing and KE at zero so the
    # negative derivative times TE isolates the saturation loss itself.
    settings: ExcIEEEDC1AParameters = ExcIEEEDC1AParameters(uelin=False, exclim=False)
    block: Block = build_exc_i_e_e_e_d_c1_a_template(VarFactory(), parameters=settings).block
    index: int = next(i for i, state in enumerate(block.state_vars) if state.name.startswith('ExciterVoltagePu_'))
    derivative: Expr = block.state_eqs[index]
    variables: dict[str, Var] = dict((variable.name.split('_')[0], variable) for variable in derivative.get_vars())
    values: dict[int, float] = dict()
    parameter: Var
    expression: Expr
    for parameter, expression in block.event_dict.items():
        if isinstance(expression, Const) and expression.value is not None:
            values[parameter.uid] = float(expression.value)
        else:
            pass
    values[variables['RegulatorOutputPu'].uid] = 0.0
    fields: np.ndarray = np.linspace(0.0, 4.0, 801)
    veragrid_loss: np.ndarray = np.empty_like(fields)
    for index in range(fields.size):
        values[variables['ExciterVoltagePu'].uid] = float(fields[index])
        veragrid_loss[index] = -float(derivative.eval_uid(values)) * settings.te

    # The ANDES ESDC quadratic fits the same two voltage/loss samples.
    ratio: float = math.sqrt(settings.efd1 * settings.seefd1 / (settings.efd2 * settings.seefd2))
    threshold: float = settings.efd2 - (settings.efd1 - settings.efd2) / (ratio - 1.0)
    gain: float = settings.efd2 * settings.seefd2 * (ratio - 1.0) ** 2 / (settings.efd1 - settings.efd2) ** 2
    andes_loss: np.ndarray = gain * np.maximum(fields - threshold, 0.0) ** 2
    midpoint: int = int(np.argmin(np.abs(fields - 2.7)))
    assert np.isclose(veragrid_loss[midpoint], 0.4904793574)
    assert np.isclose(andes_loss[midpoint], 0.5557835028)

    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(field_voltage_pu=fields, veragrid_loss=veragrid_loss,
                      andes_quadratic_loss=andes_loss)).to_csv(destination / 'saturation_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(fields, veragrid_loss, label='VeraGrid built symbolic expression')
    axes.plot(fields, andes_loss, linestyle='--', label='ANDES quadratic equation')
    axes.scatter([settings.efd1, settings.efd2],
                 [settings.efd1 * settings.seefd1, settings.efd2 * settings.seefd2],
                 label='Shared fit samples')
    axes.set(xlabel='Exciter field state (pu)', ylabel='Saturation loss (pu)',
             title='DC exciter saturation fit comparison')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'saturation_sweep.png', dpi=160)
    plt.close(figure)
    print('Losses at 2.7 pu:', veragrid_loss[midpoint], andes_loss[midpoint])


if __name__ == '__main__':
    main()
else:
    pass
