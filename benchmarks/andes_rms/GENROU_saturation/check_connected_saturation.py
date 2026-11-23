"""Compare the connected GENROU saturation constraint with ANDES."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Select the audited local ANDES checkout.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.synchronous_machines.genrou_exc_gov_rms_template import get_genrou_rms_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate both saturation constraints on the same positive flux values.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    flux: np.ndarray = np.linspace(0.7, 1.4, 141)
    first_samples: np.ndarray = np.array([0.1, 0.0])
    andes_saturation: np.ndarray = np.empty((first_samples.size, flux.size))
    grid_saturation: np.ndarray = np.empty((first_samples.size, flux.size))
    block: Block = get_genrou_rms_template(VarFactory()).block.children[0]
    index: int = next(i for i, var in enumerate(block.algebraic_vars) if var.name == 'Se')
    constraint: Expr = block.algebraic_eqs[index]
    variables: dict[str, Var] = dict((var.name, var) for var in constraint.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['S12'].uid] = 0.3
    # The regularization reference is explicitly set to zero in this experiment.
    values[variables['Se_diag_ref'].uid] = 0.0
    for branch in range(first_samples.size):
        system: Any = andes.load(str(destination / 'ieee14_full.xlsx'), default_config=True,
                                 setup=False, autogen_stale=False)
        system.GENROU.S10.v[0] = first_samples[branch]
        system.GENROU.S12.v[0] = 0.3
        assert bool(system.setup()) and bool(system.PFlow.run())
        system.TDS.init()
        model: Any = system.GENROU
        values[variables['S10'].uid] = float(first_samples[branch])
        for sample in range(flux.size):
            model.psi2.v[0] = flux[sample]
            model.Se.v[0] = 0.0
            model.l_update_var(0.0)
            model.Se.e[:] = 0.0
            model.g_update()
            andes_saturation[branch, sample] = float(model.Se.e[0] / flux[sample])
            values[variables['psi2'].uid] = float(flux[sample])
            values[variables['Se'].uid] = 0.0
            residual_zero: float = float(constraint.eval_uid(values))
            values[variables['Se'].uid] = 1.0
            residual_one: float = float(constraint.eval_uid(values))
            grid_saturation[branch, sample] = -residual_zero / (residual_one - residual_zero)
    differences: np.ndarray = grid_saturation - andes_saturation
    assert np.max(np.abs(differences)) < 1e-8
    assert np.allclose(andes_saturation[1], 0.0)
    assert np.allclose(grid_saturation[1], 0.0)
    pd.DataFrame(dict(flux_pu=flux, andes_s10_01=andes_saturation[0],
                      connected_s10_01=grid_saturation[0], difference_s10_01=differences[0],
                      andes_s10_0=andes_saturation[1], connected_s10_0=grid_saturation[1])).to_csv(
        destination / 'connected_saturation_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(2, 1, figsize=(8, 7), sharex=True)
    axes[0].plot(flux, andes_saturation[0], label='ANDES GENROU')
    axes[0].plot(flux, grid_saturation[0], linestyle='--', label='VeraGrid connected GENROU')
    axes[0].set(ylabel='Saturation factor Se', title='S10=0.1, S12=0.3')
    axes[0].legend()
    axes[1].plot(flux, differences[0])
    axes[1].set(xlabel='Flux magnitude (pu)', ylabel='VeraGrid − ANDES')
    for axis in axes:
        axis.grid(True)
    figure.tight_layout()
    figure.savefig(destination / 'connected_saturation_sweep.png', dpi=160)
    plt.close(figure)
    print('Maximum absolute difference:', float(np.max(np.abs(differences))))


if __name__ == '__main__':
    main()
else:
    pass
