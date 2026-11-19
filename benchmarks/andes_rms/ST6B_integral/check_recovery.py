"""Evaluate ST6B's actual symbolic integral derivative at regulator limits."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.st6b import build_st6b_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Save a sweep of the actual integral equation and a directional reference.

    :return: None.
    """
    plt.switch_backend('Agg')
    block: Block = build_st6b_template(VarFactory()).block
    index: int = next(position for position, variable in enumerate(block.state_vars)
                      if variable.name.startswith('avr.IntegralChannel_'))
    derivative: Expr = block.state_eqs[index]
    variables: dict[str, Var] = dict((variable.name.rsplit('_', 1)[0], variable)
                                     for variable in derivative.get_vars())
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    values[variables['avr.Kpa'].uid] = 1.0
    values[variables['avr.Kia'].uid] = 1.0
    values[variables['avr.VaMinPu'].uid] = -1.0
    values[variables['avr.VaMaxPu'].uid] = 1.0
    values[variables['avr.UsRefPu'].uid] = 0.9
    values[variables['MeasuredVoltagePu'].uid] = 1.0
    outputs: np.ndarray = np.linspace(-1.5, 1.5, 601)
    actual: np.ndarray = np.empty_like(outputs)
    for sample in range(outputs.size):
        values[variables['avr.IntegralChannel'].uid] = float(outputs[sample] + 0.1)
        actual[sample] = float(derivative.eval_uid(values))
    directional: np.ndarray = np.where(outputs > -1.0, -0.1, 0.0)
    assert np.isclose(actual[500], 0.0)
    assert np.isclose(directional[500], -0.1)
    assert np.isclose(actual[300], -0.1)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(pi_output_before_clip=outputs, actual_integral_rate=actual,
                      directional_reference_rate=directional)).to_csv(
        destination / 'recovery_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(outputs, actual, label='VeraGrid ST6B symbolic derivative')
    axes.plot(outputs, directional, linestyle='--', label='Directional reference')
    axes.axvline(-1.0, color='black', linewidth=0.7)
    axes.axvline(1.0, color='black', linewidth=0.7)
    axes.set(xlabel='Unclipped PI output (pu)', ylabel='Integral derivative (pu/s)',
             title='ST6B integral derivative with negative error')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'recovery_sweep.png', dpi=160)
    plt.close(figure)
    print('At PI = 1.0:', actual[500], 'directional reference:', directional[500])


if __name__ == '__main__':
    main()
else:
    pass
