"""Check runtime coefficient bindings in the CGMES ExcIEEEST5B wrapper."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.exc_ieee_st5b import build_exc_i_e_e_e_s_t5_b_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Compare canonical-name and active-gain changes in a built graph.

    :return: None.
    """
    plt.switch_backend('Agg')
    block: Block = build_exc_i_e_e_e_s_t5_b_template(VarFactory()).block
    canonical: list[Var] = list(var for var in block.event_dict if var.name.startswith('ExcIEEEST5B.'))
    assert len(canonical) == 17
    for variable in canonical:
        assert all(variable not in equation.get_vars() for equation in block.state_eqs)
        assert all(variable not in equation.get_vars() for equation in block.algebraic_eqs)
    output: Var = next(var for var in block.algebraic_vars if var.name.startswith('FieldForcingPu_'))
    equation: Expr = block.algebraic_eqs[block.algebraic_vars.index(output)]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in equation.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['SelectedDemandPu'].uid] = 0.1
    values[variables['VRMAX'].uid] = 5.0
    values[variables['VRMIN'].uid] = -5.0
    values[variables['KC'].uid] = 0.1
    canonical_gain: Var = next(var for var in canonical if var.name.startswith('ExcIEEEST5B.kr_'))
    gains: np.ndarray = np.linspace(10.0, 30.0, 81)
    canonical_result: np.ndarray = np.empty_like(gains)
    active_result: np.ndarray = np.empty_like(gains)
    for sample in range(gains.size):
        values[variables['KR'].uid] = 20.0
        values[canonical_gain.uid] = float(gains[sample])
        canonical_result[sample] = -float(equation.eval_uid(values))
        values[variables['KR'].uid] = float(gains[sample])
        values[canonical_gain.uid] = 20.0
        active_result[sample] = -float(equation.eval_uid(values))
    assert np.allclose(canonical_result, 2.0)
    assert np.allclose(active_result, 0.1 * gains)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(varied_gain=gains, canonical_name_change=canonical_result,
                      active_kr_change=active_result)).to_csv(destination / 'gain_binding_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(gains, canonical_result, label='Vary canonical ExcIEEEST5B.kr')
    axes.plot(gains, active_result, label='Vary active KR')
    axes.set(xlabel='Assigned gain', ylabel='Field forcing (pu)',
             title='ExcIEEEST5B duplicate coefficient entries')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'gain_binding_sweep.png', dpi=160)
    plt.close(figure)
    print('Canonical entries:', len(canonical), 'with runtime state/algebraic references: 0')


if __name__ == '__main__':
    main()
else:
    pass
