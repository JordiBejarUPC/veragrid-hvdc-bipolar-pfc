"""Inspect actual GENQEC damper equations against the ANDES time scaling."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.synchronous_machines.genqec_exc_gov_sat_template import get_genqec_rms
from VeraGridEngine.Templates.Rms.synchronous_machines.genqec_exc_gov_sat_template_references import get_genqec_rms as get_reference_genqec
from VeraGridEngine.Templates.Rms.synchronous_machines.genqec_exc_gov_sat_template_v2 import get_genqec_rms as get_genqec_v2
from VeraGridEngine.Templates.Rms.synchronous_machines.genqec_phasor_rms_template import get_genqec_phasor
from VeraGridEngine.Templates.Rms.wind_generation.generation_tensygrid_ml import GenqecBuild
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def inspect_block(root: Block, axis: str) -> float:
    """Evaluate an actual damper derivative at a prescribed residual.

    :param root: Constructed machine root, including child blocks.
    :param axis: Damper state name.
    :return: Derivative at a residual of 0.1 pu.
    """
    machine: Block = next(block for block in root.get_all_blocks()
                          if any(variable.name == axis for variable in block.state_vars))
    index: int = next(position for position, variable in enumerate(machine.state_vars)
                      if variable.name == axis)
    equation: Expr = machine.state_eqs[index]
    variables: dict[str, Var] = dict((variable.name, variable) for variable in equation.get_vars())
    assert 'Td0_2prime' not in variables and 'Tq0_2prime' not in variables
    values: dict[int, float] = dict((variable.uid, 0.0) for variable in variables.values())
    if axis == 'Psiq_prime':
        values[variables['Ed_prime'].uid] = 0.1
    else:
        values[variables['Eq_prime'].uid] = 0.1
    return float(equation.eval_uid(values))


def main() -> None:
    """Save actual equation dependencies and an analytical ANDES scaling curve.

    :return: None.
    """
    plt.switch_backend('Agg')
    blocks: tuple[Block, ...] = (
        get_genqec_rms(VarFactory()).block,
        get_genqec_v2(VarFactory()).block,
        get_reference_genqec(VarFactory()).block,
        get_genqec_phasor(VarFactory()).block,
        GenqecBuild(VarFactory(), hard_sat_type="normal").block,
        GenqecBuild(VarFactory(), hard_sat_type="ml").block,
    )
    names: tuple[str, ...] = ('polar', 'polar_v2', 'references', 'phasor', 'tensygrid_normal', 'tensygrid_ml')
    derivatives: np.ndarray = np.empty((len(blocks), 2))
    for index, block in enumerate(blocks):
        derivatives[index, 0] = inspect_block(block, 'Psiq_prime')
        derivatives[index, 1] = inspect_block(block, 'Psid_prime')
    assert np.allclose(derivatives, 0.1)
    times: np.ndarray = np.linspace(0.02, 1.0, 100)
    andes_scaling: np.ndarray = 0.1 / times
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(variant=names, q_axis_rate=derivatives[:, 0],
                      d_axis_rate=derivatives[:, 1])).to_csv(destination / 'genqec_rates.csv', index=False)
    pd.DataFrame(dict(time_constant_s=times, andes_residual_over_time=andes_scaling)).to_csv(
        destination / 'analytical_time_scaling.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(times, andes_scaling, label='ANDES-form residual / time')
    axes.axhline(derivatives[0, 0], color='tab:orange', label='All six built GENQEC configurations')
    axes.set(xlabel='Prescribed subtransient time (s)', ylabel='Derivative for residual 0.1 (pu/s)',
             title='Damper-state equation time dependence')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'time_scaling.png', dpi=160)
    plt.close(figure)
    print('GENQEC d/q derivatives:', derivatives.tolist())


if __name__ == '__main__':
    main()
else:
    pass
