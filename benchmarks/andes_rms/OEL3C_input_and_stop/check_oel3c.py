"""Inspect OEL3C input dependency and evaluate its built integrator stop."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_limiters.oel3c import build_oel3c_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep the actual integrator derivative at fixed outward commands.

    :return: None.
    """
    plt.switch_backend('Agg')
    block: Block = build_oel3c_template(VarFactory()).block
    input_var: Var = block.in_vars[0]
    equations: list[Expr] = list(block.state_eqs)
    equations.extend(block.algebraic_eqs)
    assert all(input_var.uid not in set(var.uid for var in equation.get_vars()) for equation in equations)
    equation: Expr = block.state_eqs[1]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in equation.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['oel.limIntegrator.outMin'].uid] = 0.0
    values[variables['oel.limIntegrator.outMax'].uid] = 1.0
    values[variables['oel.limIntegrator.k'].uid] = 1.0
    samples: np.ndarray = np.linspace(-0.5, 1.5, 201)
    derivatives: np.ndarray = np.empty((2, samples.size))
    for row, forcing in enumerate((-1.0, 1.0)):
        values[variables['oel.gain.y'].uid] = forcing
        for index, sample in enumerate(samples):
            values[variables['oel.limIntegrator.y'].uid] = float(sample)
            derivatives[row, index] = float(equation.eval_uid(values))
    assert derivatives[0, 0] == 0.0
    assert derivatives[1, -1] == 1.0
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(state=samples, negative_command=derivatives[0],
                      positive_command=derivatives[1])).to_csv(destination / 'integrator_rates.csv', index=False)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(samples, derivatives[0], label='command -1')
    axes.plot(samples, derivatives[1], label='command +1')
    axes.axvline(0.0, color='black', linewidth=0.7)
    axes.axvline(1.0, color='black', linewidth=0.7)
    axes.set(xlabel='Integrator state', ylabel='Built state derivative', title='OEL3C directional stops')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'integrator_rates.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
