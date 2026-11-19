"""Inspect the implicit GAST valve residual around the upper stop."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.governors.gast import GasGovernorParameters, build_gast_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main(lower: bool) -> None:
    """Evaluate actual built derivatives at the last converged valve input.

    :param lower: Inspect the lower stop instead of the upper stop.
    :return: None.
    """
    root: Path = Path(__file__).resolve().parent
    prefix: str = 'lower_valve' if lower else 'valve'
    samples: pd.DataFrame = pd.read_csv(root / f'{prefix}_limit_trajectory.csv')
    previous: float = float(samples['veragrid_LAG_y'].iloc[-1])
    command: float = float(samples['veragrid_selected_demand'].iloc[-1])
    lower_bound: float = 6.98 if lower else 0.0
    upper_bound: float = 10.8 if lower else 7.02
    bound: float = lower_bound if lower else upper_bound
    time_constant: float = 0.1
    step: float = 0.01
    parameters: GasGovernorParameters = GasGovernorParameters(
        r=0.05 / 9.0, t1=time_constant, t2=0.4, t3=3.0, ambient_limit=9.0,
        temperature_gain=2.0, valve_max=upper_bound, valve_min=lower_bound, damping=0.0)
    block: Block = build_gast_template(VarFactory(), parameters=parameters).block
    index: int = next(i for i, var in enumerate(block.state_vars) if var.name == 'ValvePu_GAST')
    equation: Expr = block.state_eqs[index]
    variables: dict[str, Var] = dict((var.name.split('_')[0], var) for var in equation.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['FuelDemandPu'].uid] = command
    values[variables['T1'].uid] = time_constant
    values[variables['VMAX'].uid] = upper_bound
    values[variables['VMIN'].uid] = lower_bound
    candidates: np.ndarray = np.linspace(bound - 0.003, bound + 0.003, 601)
    residual: np.ndarray = np.empty_like(candidates)
    for sample in range(candidates.size):
        values[variables['ValvePu'].uid] = float(candidates[sample])
        derivative: float = float(equation.eval_uid(values))
        residual[sample] = candidates[sample] - previous - step * derivative
    # Each algebraic branch has a candidate root on the opposite side of the stop.
    free_root: float = (previous + step * command / time_constant) / (1.0 + step / time_constant)
    stopped_root: float = previous
    if lower:
        assert free_root < bound < previous and stopped_root > bound and command < bound
        assert np.max(residual[candidates <= bound]) < 0.0
        assert np.min(residual[candidates > bound]) > 0.0
    else:
        assert previous < bound < free_root and stopped_root < bound and command > bound
        assert np.max(residual[candidates < bound]) < 0.0
        assert np.min(residual[candidates >= bound]) > 0.0
    pd.DataFrame(dict(valve_candidate=candidates, backward_euler_residual=residual)).to_csv(
        root / f'{prefix}_step_residual.csv', index=False)
    pd.DataFrame(dict(previous_valve=[previous], frozen_command=[command], bound=[bound],
                      step_s=[step], time_constant_s=[time_constant], free_branch_root=[free_root],
                      stopped_branch_root=[stopped_root])).to_csv(root / f'{prefix}_step_residual_summary.csv', index=False)
    plt.switch_backend('Agg')
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(candidates, residual, label='Actual built valve residual')
    axes.axhline(0.0, color='black', linewidth=0.8)
    axes.axvline(bound, color='red', linestyle='--', label='Valve bound')
    axes.set(xlabel='Candidate valve state (pu)', ylabel='Backward-Euler residual (pu)',
             title='GAST valve step with command frozen at last saved value')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(root / f'{prefix}_step_residual.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main(False)
    main(True)
else:
    pass
