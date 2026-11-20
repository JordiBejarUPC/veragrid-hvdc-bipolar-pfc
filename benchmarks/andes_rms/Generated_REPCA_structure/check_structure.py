"""Inspect the generated REPCA algebraic incidence and local input usage."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.repca import build_repca_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Check structural equation incidence with external inputs treated as known.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    block: Block = build_repca_template(VarFactory()).block
    input_uids: set[int] = set(variable.uid for variable in block.in_vars)
    unknowns: list[Var] = list(variable for variable in block.algebraic_vars if variable.uid not in input_uids)
    indices: dict[int, int] = dict((variable.uid, index) for index, variable in enumerate(unknowns))
    pairs: list[tuple[int, int]] = list()
    for row, equation in enumerate(block.algebraic_eqs):
        for variable in equation.get_vars():
            column: int | None = indices.get(variable.uid, None)
            if column is not None:
                pairs.append((row, column))
            else:
                pass
    matrix: csr_matrix = csr_matrix((np.ones(len(pairs)),
                                     (list(pair[0] for pair in pairs), list(pair[1] for pair in pairs))),
                                    shape=(len(block.algebraic_eqs), len(unknowns)))
    matched: np.ndarray = maximum_bipartite_matching(matrix, perm_type='row')
    degree: np.ndarray = np.asarray(matrix.getnnz(axis=0))
    assert len(unknowns) == 57 and matrix.shape[0] == 37
    assert int(np.count_nonzero(matched >= 0)) == 37 and int(np.count_nonzero(degree == 0)) == 18
    equations: list[Expr] = list(block.state_eqs)
    equations.extend(block.algebraic_eqs)
    used_uids: set[int] = set(variable.uid for equation in equations for variable in equation.get_vars())
    assert sum(variable.uid in used_uids for variable in block.in_vars) == 2
    pd.DataFrame(dict(variable=list(var.name for var in unknowns), equation_occurrences=degree,
                      matched_equation=matched)).to_csv(destination / 'algebraic_incidence.csv', index=False)
    pd.DataFrame(dict(input=list(var.name for var in block.in_vars),
                      appears_in_state_or_algebraic_equations=list(var.uid in used_uids for var in block.in_vars))).to_csv(
        destination / 'input_usage.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(9, 5))
    axes.spy(matrix, markersize=3)
    axes.set(xlabel='Non-input algebraic variable', ylabel='Algebraic equation',
             title='Generated REPCA local algebraic equation incidence')
    figure.tight_layout()
    figure.savefig(destination / 'incidence.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
