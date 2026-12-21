"""Compare actual standalone GENROU saturation with local ANDES GENROU."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Use the audited local ANDES checkout.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.common.auxiliary_functions import _quadratic_saturation
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep flux for positive and zero first saturation sample.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    flux: np.ndarray = np.linspace(0.7, 1.4, 141)
    first_samples: np.ndarray = np.array([0.1, 0.0])
    andes_saturation: np.ndarray = np.empty((first_samples.size, flux.size))
    veragrid_saturation: np.ndarray = np.empty((first_samples.size, flux.size))
    factory: VarFactory = VarFactory()
    psi: Var = factory.add_var('psi')
    sample_10: Var = factory.add_var('s10')
    sample_12: Var = factory.add_var('s12')
    expression: Expr = _quadratic_saturation(psi, sample_10, sample_12, factory)
    values: dict[int, float] = dict([(psi.uid, 0.0), (sample_10.uid, 0.0), (sample_12.uid, 0.3)])
    for branch in range(first_samples.size):
        system: Any = andes.load(str(destination / 'ieee14_full.xlsx'), default_config=True,
                                 setup=False, autogen_stale=False)
        system.GENROU.S10.v[0] = first_samples[branch]
        system.GENROU.S12.v[0] = 0.3
        assert bool(system.setup()) and bool(system.PFlow.run())
        system.TDS.init()
        model: Any = system.GENROU
        values[sample_10.uid] = float(first_samples[branch])
        for sample in range(flux.size):
            model.psi2.v[0] = flux[sample]
            model.Se.v[0] = 0.0
            model.l_update_var(0.0)
            model.Se.e[:] = 0.0
            model.g_update()
            andes_saturation[branch, sample] = float(model.Se.e[0] / flux[sample])
            values[psi.uid] = float(flux[sample])
            veragrid_saturation[branch, sample] = float(expression.eval_uid(values))
    assert np.isclose(andes_saturation[0, 80], 0.1907893907318649)
    assert np.isclose(veragrid_saturation[0, 80], 0.1866025403784438)
    assert np.allclose(andes_saturation[1], 0.0)
    assert veragrid_saturation[1, -1] > 0.0
    pd.DataFrame(dict(flux_pu=flux, andes_s10_01=andes_saturation[0],
                      veragrid_s10_01=veragrid_saturation[0], andes_s10_0=andes_saturation[1],
                      veragrid_s10_0=veragrid_saturation[1])).to_csv(
        destination / 'saturation_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    for branch in range(first_samples.size):
        axes[branch].plot(flux, andes_saturation[branch], label='ANDES GENROU actual equation')
        axes[branch].plot(flux, veragrid_saturation[branch], label='VeraGrid standalone helper')
        axes[branch].set(xlabel='Flux magnitude (pu)', title=f'S10={first_samples[branch]:g}, S12=0.3')
        axes[branch].grid(True)
    axes[0].set_ylabel('Saturation factor Se')
    axes[0].legend()
    figure.tight_layout()
    figure.savefig(destination / 'saturation_sweep.png', dpi=160)
    plt.close(figure)
    print('At flux 1.1, S10 0.1: ANDES', andes_saturation[0, 80],
          'VeraGrid standalone', veragrid_saturation[0, 80])


if __name__ == '__main__':
    main()
else:
    pass
