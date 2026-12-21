"""Evaluate the grid-forming VSC's symbolic current-reference limiter."""

from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use('Agg')
from matplotlib import pyplot as plt

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.converters.vsc_gfm import VscGfmBuild
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep q-reference and compare the symbolic output with a unit circle.

    :return: None.
    """
    # Locate the actual built residuals, rather than duplicating their formulas.
    block: Block = VscGfmBuild(VarFactory()).block
    d_equation: Expr = next(
        equation for equation in block.algebraic_eqs
        if {'i_d_ref_sat', 'i_d_ref_aw', 'i_q_ref_aw', 'iq_c', 'I_max'}
        <= {variable.name for variable in equation.get_vars()}
    )
    q_equation: Expr = next(
        equation for equation in block.algebraic_eqs
        if {'i_q_ref_sat', 'i_q_ref_aw', 'I_max'}
        == {variable.name for variable in equation.get_vars()}
    )
    variables: dict[str, Var] = dict(
        (variable.name, variable) for variable in d_equation.get_vars()
    )
    for variable in q_equation.get_vars():
        variables[variable.name] = variable

    # Hold measured q current at zero and request one pu on the d axis.
    values: dict[int, float] = dict(
        (variable.uid, 0.0) for variable in variables.values()
    )
    values[variables['I_max'].uid] = 1.0
    values[variables['i_d_ref_aw'].uid] = 1.0
    requests: np.ndarray = np.linspace(-1.2, 1.2, 1201)
    d_output: np.ndarray = np.empty_like(requests)
    q_output: np.ndarray = np.empty_like(requests)
    for index in range(requests.size):
        values[variables['i_q_ref_aw'].uid] = float(requests[index])
        d_output[index] = -float(d_equation.eval_uid(values))
        q_output[index] = -float(q_equation.eval_uid(values))
    magnitude: np.ndarray = np.hypot(d_output, q_output)
    negative_one_index: int = int(np.argmin(np.abs(requests + 1.0)))
    assert np.isclose(magnitude[negative_one_index], np.sqrt(2.0))

    # Save the full sweep and the analytical circle bound for inspection.
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(q_request_pu=requests, d_reference_pu=d_output,
                      q_reference_pu=q_output, reference_magnitude_pu=magnitude)).to_csv(
        destination / 'current_reference_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(requests, magnitude, label='VeraGrid symbolic reference magnitude')
    axes.axhline(1.0, color='black', linestyle='--', label='Unit current circle')
    axes.set(xlabel='Requested q-axis current (pu)', ylabel='Reference magnitude (pu)',
             title='GFM limiter: measured q current 0, d request 1 pu')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'current_reference_sweep.png', dpi=160)
    plt.close(figure)
    print('Magnitude at q request -1:', magnitude[negative_one_index])
    print('Maximum sampled magnitude:', float(np.max(magnitude)))


if __name__ == '__main__':
    main()
else:
    pass
