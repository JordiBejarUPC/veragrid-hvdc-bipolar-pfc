"""Check EXAC4 zero-denominator lead-lag handling in both implementations."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.alternator_rectifier import AlternatorRectifierParameters
from VeraGridEngine.Templates.Rms.excitation_systems.exac4 import build_exac4_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate the zero-lag constraint and bypass at prescribed inputs.

    :return: None.
    """
    plt.switch_backend('Agg')
    root: Path = Path(__file__).resolve().parents[3]
    destination: Path = Path(__file__).resolve().parent
    inputs: np.ndarray = np.linspace(-0.05, 0.05, 101)
    rates: np.ndarray = np.empty((2, inputs.size))
    block: Block = build_exac4_template(
        VarFactory(), parameters=AlternatorRectifierParameters(tc=0.0, tb=0.0)).block
    variables: dict[str, Var] = dict((var.name, var) for var in block.algebraic_vars)
    phase_eq: Expr = next(eq for eq in block.algebraic_eqs if variables['PhasePu_EXAC4'] in eq.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in phase_eq.get_vars())
    assert all(var.name != 'PhasePuState_EXAC4' for var in block.state_vars)
    for index, lead in enumerate((0.0, 0.1)):
        system: Any = andes.load(str(root / 'benchmarks/andes_rms/Kundur/kundur_ieee_no_shunt.json'),
                                 default_config=True, setup=False, autogen_stale=False)
        system.add('EXAC4', dict(idx='ex', syn=1, TB=0.0, TC=lead))
        assert bool(system.setup())
        assert bool(system.PFlow.run())
        system.TDS.init()
        assert bool(system.TDS.initialized)
        model: Any = system.EXAC4
        assert float(model.LL_LT.z1[0]) == 1.0
        for sample in range(inputs.size):
            model.vi.v[:] = inputs[sample]
            model.LL_x.v[:] = inputs[sample]
            model.LL_y.v[:] = 0.0
            model.l_update_var(0.0)
            model.LL_x.e[:] = 0.0
            model.LL_y.e[:] = 0.0
            model.f_update()
            model.g_update()
            assert abs(float(model.LL_x.e[0])) < 1e-12
            rates[index, sample] = -float(model.LL_y.e[0])
    veragrid: np.ndarray = np.empty_like(inputs)
    for sample in range(inputs.size):
        values[variables['LimitedErrorPu_EXAC4'].uid] = float(inputs[sample])
        veragrid[sample] = -float(phase_eq.eval_uid(values))
    assert np.allclose(rates, inputs, atol=1e-12)
    assert np.allclose(veragrid, inputs, atol=1e-12)
    rejected: bool = False
    try:
        build_exac4_template(VarFactory(), parameters=AlternatorRectifierParameters(tc=0.1, tb=0.0))
    except ValueError:
        rejected = True
    else:
        pass
    assert rejected
    pd.DataFrame(dict(input_error=inputs, andes_tc_zero=rates[0], andes_tc_point_one=rates[1],
                      veragrid_both_zero=veragrid)).to_csv(destination / 'zero_time_sweep.csv', index=False)
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.plot(inputs, rates[0], label='ANDES TC=0, TB=0')
    axes.plot(inputs, rates[1], linestyle=':', label='ANDES TC=0.1, TB=0')
    axes.plot(inputs, veragrid, linestyle='--', label='VeraGrid TC=0, TB=0')
    axes.set(xlabel='Limited input (pu)', ylabel='Phase output (pu)', title='EXAC4 zero-lag bypass')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'zero_time_sweep.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
