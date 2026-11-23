"""Evaluate the built generic-load recovery equations around equilibrium."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.IO.cim.cgmes.dynamics.schema import GenericNonLinearLoadModelKind
from VeraGridEngine.Templates.Rms.load_characteristics.load_generic_non_linear import build_load_generic_non_linear_template
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep the actual built active recovery derivative at fixed voltage.

    :return: None.
    """
    plt.switch_backend('Agg')
    samples: np.ndarray = np.linspace(-0.2, 0.2, 201)
    derivatives: np.ndarray = np.empty((2, samples.size))
    kinds: tuple[GenericNonLinearLoadModelKind, GenericNonLinearLoadModelKind] = (
        GenericNonLinearLoadModelKind.exponentialRecovery,
        GenericNonLinearLoadModelKind.loadAdaptive,
    )
    for row, kind in enumerate(kinds):
        # Fix equal target and static powers, so zero is the common equilibrium.
        equation: Expr = build_load_generic_non_linear_template(
            VarFactory(), model_kind=kind, tp_value=1.0, tq_value=1.0,
        ).block.children[1].state_eqs[0]
        variables: dict[str, Var] = dict((var.name.split('_')[0], var) for var in equation.get_vars())
        values: dict[int, float] = dict((var.uid, 1.0) for var in variables.values())
        for index, sample in enumerate(samples):
            values[variables['ActiveRecovery'].uid] = float(sample)
            derivatives[row, index] = float(equation.eval_uid(values))
    assert np.allclose(derivatives[0], -samples)
    assert np.allclose(derivatives[1], samples)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(recovery=samples, exponential_derivative=derivatives[0],
                      adaptive_derivative=derivatives[1])).to_csv(destination / 'derivatives.csv', index=False)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(samples, derivatives[0], label='exponentialRecovery')
    axes.plot(samples, derivatives[1], label='loadAdaptive')
    axes.axhline(0.0, color='black', linewidth=0.7)
    axes.set(xlabel='Active recovery state', ylabel='State derivative',
             title='Built load recovery equations at equal target and static powers')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'derivatives.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
