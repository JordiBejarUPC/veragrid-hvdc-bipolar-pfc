"""Compare prescribed REPCA1 power-error and output flag behavior."""
from pathlib import Path
import sys
from typing import Any

# Use the audited local ANDES source checkout.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.repca1_active_plant import build_repca1_active_plant_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate both generated paths with selected internal signals prescribed.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    source: Path = destination.parent / 'REECB_limit/ieee14_reecb1.json'
    system: Any = andes.load(str(source), default_config=True, setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.REPCA1
    block: Block = build_repca1_active_plant_template(VarFactory()).block
    state_index: int = next(index for index, var in enumerate(block.state_vars)
                            if var.name.startswith('PlantPowerIntegral_'))
    derivative: Expr = block.state_eqs[state_index]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in derivative.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    for parameter, initial in block.event_dict.items():
        if parameter.uid in values and initial.value is not None:
            values[parameter.uid] = float(initial.value)
        else:
            pass
    values[variables['PlantPowerIntegral'].uid] = 0.6
    values[variables['FilteredPlantPowerPu'].uid] = 0.5
    model.fdbd_y.v[:] = 0.0
    errors: np.ndarray = np.linspace(-0.3, 0.3, 121)
    outputs: np.ndarray = np.empty((3, errors.size))
    for index, error in enumerate(errors):
        model.Plerr.v[:] = error
        model.Perr.v[:] = 0.0
        for flag in (0, 1):
            # Set the switch output explicitly; it is a prescribed internal mode.
            model.SWPL.s1[:] = flag
            model.Perr.e[:] = 0.0
            model.g_update()
            outputs[flag, index] = float(model.Perr.e[0])
        values[variables['PlantPowerOrderPu'].uid] = 0.5 + float(error)
        outputs[2, index] = float(derivative.eval_uid(values))
    assert np.allclose(outputs[0], 0.0)
    assert np.allclose(outputs[1], errors)
    assert np.allclose(outputs[2], errors)
    model.s6_y.v[:] = 0.4
    gated: np.ndarray = np.empty(2)
    for flag in (0, 1):
        model.SWF.s1[:] = flag
        model.Pext.e[:] = 0.0
        model.g_update()
        gated[flag] = float(model.Pext.e[0])
    assert np.allclose(gated, (0.0, 0.4))
    pd.DataFrame(dict(power_error=errors, andes_plflag_zero=outputs[0],
                      andes_plflag_one=outputs[1], veragrid_integral_rate=outputs[2])).to_csv(
        destination / 'power_error_sweep.csv', index=False,
    )
    pd.DataFrame(dict(prescribed_fflag=(0, 1), andes_output_contribution=gated)).to_csv(
        destination / 'output_gate.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(errors, outputs[0], label='ANDES PLflag=0 power-error contribution')
    axes.plot(errors, outputs[1], label='ANDES PLflag=1 power-error contribution')
    axes.plot(errors, outputs[2], linestyle='--', label='VeraGrid integrator rate, KIG=1')
    axes.set(xlabel='Prescribed plant power error (pu)', ylabel='Error contribution / state rate',
             title='REPCA1 active power error path')
    axes.grid(True)
    axes.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(destination / 'power_error_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
