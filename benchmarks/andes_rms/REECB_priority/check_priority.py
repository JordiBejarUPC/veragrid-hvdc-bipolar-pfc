"""Compare actual ANDES REECB1 priority branches with generated REECB equations."""
from pathlib import Path
import sys
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Select the audited ANDES checkout.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.reecb import build_reecb_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate both priority branches at prescribed internal current values.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    case: Path = destination.parent / 'REECB_limit/ieee14_reecb1.json'
    block: Block = build_reecb_template(VarFactory()).block
    reactive: Var = next(var for var in block.algebraic_vars if var.name == 'ctrl.IqMin.y_REECB')
    active: Var = next(var for var in block.algebraic_vars if var.name == 'ctrl.idCmdPu_REECB')
    reactive_eq: Expr = block.algebraic_eqs[block.algebraic_vars.index(reactive)]
    active_eq: Expr = block.algebraic_eqs[block.algebraic_vars.index(active)]
    variables: dict[str, Var] = dict((var.name, var) for group in (reactive_eq.get_vars(), active_eq.get_vars())
                                    for var in group)
    flags: list[Var] = list(var for var in block.event_dict
                            if var.name in ('ctrl.PQFlag_REECB', 'ctrl.currentLimitsCalculation1.PQFlag_REECB'))
    assert len(flags) == 2
    assert all(flag not in reactive_eq.get_vars() and flag not in active_eq.get_vars() for flag in flags)
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['ctrl.currentLimitsCalculation1.IMaxPu_REECB'].uid] = 1.0
    values[variables['ctrl.firstOrder3.y_REECB'].uid] = 0.6
    values[variables['ctrl.division1.y_REECB'].uid] = 1.2
    rows: list[dict[str, float | int]] = list()
    for priority in (0, 1):
        system: Any = andes.load(str(case), default_config=True, setup=False, autogen_stale=False)
        system.REECB1.PQFLAG.v[0] = priority
        system.REECB1.Imax.v[0] = 1.0
        assert bool(system.setup()) and bool(system.PFlow.run())
        system.TDS.init()
        assert bool(system.TDS.test_ok)
        model: Any = system.REECB1
        assert float(model.SWPQ.s0[0]) == float(priority == 0)
        assert float(model.SWPQ.s1[0]) == float(priority == 1)
        # Use consistent interior limiter outputs, then update dependent services.
        model.Ipmax.v[:] = 1.0
        model.Iqmax.v[:] = 1.0
        lower: np.ndarray = model.Iqmin.v
        assert np.allclose(lower, -1.0)
        model.IpHL_x.v[:] = 0.6
        model.IqHL_x.v[:] = 0.6
        model.l_update_var(0.0)
        model.b_update()
        model.s_update_var()
        assert np.allclose(model.IpHL_y.v, 0.6) and np.allclose(model.IqHL_y.v, 0.6)
        model.Ipmax.v[:] = 0.0
        model.Iqmax.v[:] = 0.0
        model.Ipmax.e[:] = 0.0
        model.Iqmax.e[:] = 0.0
        model.g_update()
        andes_ipmax: float = float(model.Ipmax.e[0])
        andes_iqmax: float = float(model.Iqmax.e[0])
        for flag in flags:
            values[flag.uid] = float(priority)
        grid_capability: float = -float(reactive_eq.eval_uid(values))
        grid_active_command: float = -float(active_eq.eval_uid(values))
        rows.append(dict(priority=priority, andes_active_ceiling=andes_ipmax,
                         andes_reactive_ceiling=andes_iqmax, veragrid_active_output=grid_active_command,
                         veragrid_iqmin_variable=grid_capability))
    frame: pd.DataFrame = pd.DataFrame(rows)
    assert np.allclose(frame['andes_active_ceiling'], [0.8, 1.0])
    assert np.allclose(frame['andes_reactive_ceiling'], [1.0, 0.8])
    assert np.allclose(frame['veragrid_active_output'], [1.0, 1.0])
    assert np.allclose(frame['veragrid_iqmin_variable'], [0.8, 0.8])
    frame.to_csv(destination / 'priority_comparison.csv', index=False)
    figure, axes = plt.subplots(1, 2, figsize=(9, 4), sharey=True)
    positions: np.ndarray = np.arange(2)
    axes[0].bar(positions - 0.18, frame['andes_active_ceiling'], 0.36, label='ANDES active ceiling')
    axes[0].bar(positions + 0.18, frame['veragrid_active_output'], 0.36, label='VeraGrid active output')
    axes[1].bar(positions - 0.18, frame['andes_reactive_ceiling'], 0.36, label='ANDES reactive ceiling')
    axes[1].bar(positions + 0.18, frame['veragrid_iqmin_variable'], 0.36, label='VeraGrid IqMin variable')
    for axis in axes:
        axis.set_xticks(positions, ['Q priority (0)', 'P priority (1)'])
        axis.grid(True, axis='y')
        axis.legend(fontsize=8)
    axes[0].set_ylabel('Prescribed-point value (pu)')
    figure.suptitle('REECB priority paths with 0.6 pu internal currents')
    figure.tight_layout()
    figure.savefig(destination / 'priority_comparison.png', dpi=160)
    plt.close(figure)
    print(frame.to_string(index=False))


if __name__ == '__main__':
    main()
else:
    pass
