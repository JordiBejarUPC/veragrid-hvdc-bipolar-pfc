"""Compare initial speed-error signs for Pelton and related ANDES HYGOV."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.governors.gov_hydro_pelton import build_gov_hydro_pelton_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep speed with neutral acceleration and matched operating references.

    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parents[3]
    system: Any = andes.load(str(root / 'benchmarks/andes_rms/Kundur/kundur_ieee_no_shunt.json'),
                             default_config=True, setup=False, autogen_stale=False)
    system.add('HYGOV', dict(idx='hg', syn=1, R=0.05))
    assert bool(system.setup())
    assert bool(system.PFlow.run())
    system.TDS.init()
    model: Any = system.HYGOV
    model.R.v[:] = 0.05
    model.pref.v[:] = 0.025
    model.dg.v[:] = 0.5
    model.pd.v[:] = 0.0
    model.paux.v[:] = 0.0
    block: Block = build_gov_hydro_pelton_template(VarFactory()).block.children[0]
    derivative: Expr = next(eq for var, eq in zip(block.state_vars, block.state_eqs)
                            if var.name.startswith('PeltonGovernorIntegralPu_'))
    variables: dict[str, Var] = dict((var.name, var) for var in derivative.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['GovHydroPelton.tx_GovHydroPelton'].uid] = 0.5
    values[variables['GovHydroPelton.bp_GovHydroPelton'].uid] = 0.05
    speeds: np.ndarray = np.linspace(0.98, 1.02, 101)
    pelton_rate: np.ndarray = np.empty_like(speeds)
    andes_error: np.ndarray = np.empty_like(speeds)
    for sample in range(speeds.size):
        values[variables['OmegaPu_GovHydroPelton'].uid] = float(speeds[sample])
        pelton_rate[sample] = float(derivative.eval_uid(values))
        model.wd.v[:] = speeds[sample] - 1.0
        model.pd.e[:] = 0.0
        model.g_update()
        andes_error[sample] = float(model.pd.e[0])
    assert np.allclose(pelton_rate, (speeds - 1.0) / 0.5, atol=1e-12)
    assert np.allclose(andes_error, 1.0 - speeds, atol=1e-12)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(speed=speeds, pelton_integrator_rate=pelton_rate, andes_hygov_input_error=andes_error)).to_csv(
        destination / 'speed_sign_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(speeds, pelton_rate, label='VeraGrid Pelton integral rate')
    axes.plot(speeds, andes_error, label='ANDES HYGOV input error')
    axes.set(xlabel='Speed (pu)', ylabel='Prescribed-point response', title='Hydro governor speed-response signs')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'speed_sign_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
