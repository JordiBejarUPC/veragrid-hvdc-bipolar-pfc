"""Compare VeraGrid's symbolic FEX characteristic with ANDES branch equations."""

from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use('Agg')
from matplotlib import pyplot as plt

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.synchronous_machines.genrou_exc_gov_rms_template import _esst3a_fex
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def andes_fex(value: float) -> float:
    """Evaluate the ordered ESAC1A piecewise branches from ANDES source.

    :param value: Normalized rectifier loading.
    :return: Rectifier factor.
    """
    if value <= 0.0:
        return 1.0
    elif value <= 0.433:
        return 1.0 - 0.577 * value
    elif value <= 0.75:
        return float(np.sqrt(0.75 - value * value))
    elif value <= 1.0:
        return 1.732 * (1.0 - value)
    else:
        return 0.0


def main() -> None:
    """Save a sweep and exact boundary points of both characteristics.

    :return: None.
    """
    # Include exact branch boundaries and nearby values in addition to the grid.
    loading: np.ndarray = np.unique(np.concatenate((
        np.linspace(-0.1, 1.1, 1201),
        np.array([0.0, 0.433, 0.75, 1.0, 0.433 - 1e-8, 0.433 + 1e-8,
                  0.75 - 1e-8, 0.75 + 1e-8]),
    )))
    variable: Var = VarFactory().add_var('IN')
    expression: Expr = _esst3a_fex(variable)
    actual: np.ndarray = np.array([expression.eval_uid(dict(((variable.uid, float(value)),)))
                                   for value in loading], dtype=float)
    reference: np.ndarray = np.array([andes_fex(float(value)) for value in loading], dtype=float)
    boundary: int = int(np.flatnonzero(loading == 0.75)[0])
    assert np.isclose(actual[boundary], 0.433)
    assert np.isclose(reference[boundary], np.sqrt(0.75 - 0.75 ** 2))
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(normalized_loading=loading, veragrid_fex=actual,
                      andes_piecewise_fex=reference, difference=actual-reference)).to_csv(
        destination / 'fex_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(2, 1, figsize=(8, 7), sharex=True)
    axes[0].plot(loading, actual, label='VeraGrid symbolic FEX')
    axes[0].plot(loading, reference, linestyle='--', label='ANDES ordered branches')
    axes[0].set_ylabel('Rectifier factor')
    axes[0].legend()
    axes[1].plot(loading, actual - reference)
    axes[1].set(xlabel='Normalized loading', ylabel='VeraGrid − ANDES')
    for axis in axes:
        axis.grid(True)
    figure.tight_layout()
    figure.savefig(destination / 'fex_sweep.png', dpi=160)
    plt.close(figure)
    print('FEX at 0.75:', actual[boundary], reference[boundary])
    print('Largest sampled absolute difference:', float(np.max(np.abs(actual-reference))))


if __name__ == '__main__':
    main()
else:
    pass
