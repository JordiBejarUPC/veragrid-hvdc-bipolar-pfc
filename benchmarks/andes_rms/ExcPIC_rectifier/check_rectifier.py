"""Compare the built ExcPIC rectifier path with the ANDES ESST3A characteristic."""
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
from VeraGridEngine.Templates.Rms.excitation_systems.exc_pic import ExcPICParameters, build_exc_p_i_c_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep the common normalized current over four rectifier regions.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    case: Path = destination.parent / 'GENROU_saturation/ieee14_full.xlsx'
    system: Any = andes.load(str(case), default_config=True, setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    model: Any = system.ESST3A
    settings: ExcPICParameters = ExcPICParameters(te=1.0, ke=1.0, kp=1.0, ki=0.0, kc=1.0)
    block: Block = build_exc_p_i_c_template(VarFactory(), parameters=settings).block
    state_index: int = next(i for i, var in enumerate(block.state_vars) if var.name.startswith('FieldState_'))
    derivative: Expr = block.state_eqs[state_index]
    variables: dict[str, Var] = dict((var.name.split('_ExcPIC_')[0], var) for var in derivative.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['VtRePu'].uid] = 1.0
    values[variables['VrPu'].uid] = 1.0
    currents: np.ndarray = np.linspace(0.0, 1.2, 241)
    grid_factor: np.ndarray = np.empty_like(currents)
    andes_factor: np.ndarray = np.empty_like(currents)
    for sample in range(currents.size):
        values[variables['IfdPu'].uid] = float(currents[sample])
        grid_factor[sample] = float(derivative.eval_uid(values))
        model.IN.v[0] = currents[sample]
        model.FEX_y.v[0] = 0.0
        model.FEX_y.e[:] = 0.0
        # ANDES's generated NumPy select evaluates inactive sqrt branches too.
        with np.errstate(invalid='ignore'):
            model.g_update()
        andes_factor[sample] = float(model.FEX_y.e[0])
    assert np.isclose(grid_factor[-1], -0.3464)
    assert np.isclose(andes_factor[-1], 0.0)
    assert np.isclose(grid_factor[100], andes_factor[100])
    pd.DataFrame(dict(normalized_current=currents, excpic_field_rate=grid_factor,
                      andes_esst3a_fex=andes_factor)).to_csv(destination / 'rectifier_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(currents, grid_factor, label='ExcPIC built field derivative')
    axes.plot(currents, andes_factor, label='ANDES ESST3A FEX residual')
    axes.axhline(0.0, color='black', linewidth=0.7)
    axes.set(xlabel='Normalized field-current loading', ylabel='Factor / field rate',
             title='ExcPIC and ANDES ESST3A rectifier characteristics')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'rectifier_sweep.png', dpi=160)
    plt.close(figure)
    print('At loading 1.2: ExcPIC', grid_factor[-1], 'ANDES FEX', andes_factor[-1])


if __name__ == '__main__':
    main()
else:
    pass
