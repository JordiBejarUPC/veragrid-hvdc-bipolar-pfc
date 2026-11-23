"""Evaluate the generated SCL1C hysteresis and integrator signal chain."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_limiters.scl1c import build_scl1c_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate the overexcitation PI chain at prescribed intermediate signals.

    :return: None.
    """
    plt.switch_backend('Agg')
    block: Block = build_scl1c_template(VarFactory()).block
    equations: list[Expr] = list(block.algebraic_eqs[17:21])
    equations.append(block.state_eqs[3])
    variables: dict[str, Var] = dict()
    for equation in equations:
        for variable in equation.get_vars():
            variables[variable.name.rsplit('_', 1)[0]] = variable
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    # These thresholds correspond to limits -1 and +1 with Tol=1e-5.
    values[variables['scl.limPIOel.hysteresisMax.uHigh'].uid] = 1.0
    values[variables['scl.limPIOel.hysteresisMax.uLow'].uid] = 0.99998
    values[variables['scl.limPIOel.hysteresisMin.uHigh'].uid] = -0.99998
    values[variables['scl.limPIOel.hysteresisMin.uLow'].uid] = -1.0
    values[variables['scl.switchOel.y'].uid] = 0.1
    values[variables['scl.limPIOel.integrator.k'].uid] = 1.0
    outputs: tuple[str, ...] = ('scl.limPIOel.hysteresisMax.y',
                                'scl.limPIOel.hysteresisMin.y',
                                'scl.limPIOel.switch1.u2',
                                'scl.limPIOel.switch1.y')
    samples: np.ndarray = np.linspace(-1.5, 1.5, 301)
    result: np.ndarray = np.empty((5, samples.size))
    for index, sample in enumerate(samples):
        values[variables['scl.limPIOel.add.y'].uid] = float(sample)
        # Each selected residual has its corresponding output with coefficient one.
        for row, output in enumerate(outputs):
            values[variables[output].uid] = 0.0
            calculated: float = -float(equations[row].eval_uid(values))
            values[variables[output].uid] = calculated
            result[row, index] = calculated
        result[4, index] = float(equations[4].eval_uid(values))
    assert np.allclose(result[:, 150], (0.0, 2.0, -1.0, 0.2, 0.2))
    assert np.allclose(result[:, -1], (2.0, 2.0, 3.0, -0.2, -0.2))
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(input=samples, maximum_flag=result[0], minimum_flag=result[1],
                      switch_control=result[2], switch_output=result[3],
                      integrator_derivative=result[4])).to_csv(destination / 'sweep.csv', index=False)
    figure, axes = plt.subplots(2, 1, figsize=(7, 6), sharex=True)
    axes[0].plot(samples, result[0], label='maximum flag')
    axes[0].plot(samples, result[1], label='minimum flag')
    axes[0].plot(samples, result[2], label='switch control')
    axes[1].plot(samples, result[4], label='integrator derivative')
    axes[1].axhline(0.0, color='black', linewidth=0.7)
    for axis in axes:
        axis.axvline(-1.0, color='black', linewidth=0.5)
        axis.axvline(1.0, color='black', linewidth=0.5)
        axis.grid(True)
        axis.legend()
    axes[0].set(ylabel='Flag / control', title='SCL1C overexcitation PI at prescribed signals')
    axes[1].set(xlabel='PI sum', ylabel='Integrator derivative')
    figure.tight_layout()
    figure.savefig(destination / 'sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
