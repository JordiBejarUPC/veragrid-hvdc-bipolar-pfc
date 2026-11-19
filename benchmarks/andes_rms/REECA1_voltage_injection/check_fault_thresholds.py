"""Compare REECA1 voltage-fault flag boundaries in both implementations."""
from pathlib import Path
import sys
from typing import Any

# Select the audited local ANDES checkout.
sys.path.insert(0, '/home/santi/Git/GitHub/andes')
import andes
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.renewable_controls.reeca1_voltage_support import build_reeca1_voltage_support_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Evaluate the actual fault flag at and around both voltage limits.

    :return: None.
    """
    plt.switch_backend('Agg')
    destination: Path = Path(__file__).resolve().parent
    case: Path = destination.parent / 'WTARA1_initial_pitch/ieee14_wt3.xlsx'
    system: Any = andes.load(str(case), default_config=True, setup=False, autogen_stale=False)
    assert bool(system.setup()) and bool(system.PFlow.run())
    system.TDS.init()
    assert bool(system.TDS.test_ok)
    model: Any = system.REECA1
    model.Vdip.v[:] = 0.9
    model.Vup.v[:] = 1.1
    block: Block = build_reeca1_voltage_support_template(VarFactory()).block
    index: int = next(i for i, var in enumerate(block.algebraic_vars) if var.name.startswith('VoltageDipFlag_'))
    equation: Expr = block.algebraic_eqs[index]
    variables: dict[str, Var] = dict((var.name.rsplit('_', 1)[0], var) for var in equation.get_vars())
    values: dict[int, float] = dict((var.uid, 0.0) for var in variables.values())
    values[variables['VDIP'].uid] = 0.9
    values[variables['VUP'].uid] = 1.1
    voltages: np.ndarray = np.array((0.899999, 0.9, 0.900001, 1.0, 1.099999, 1.1, 1.100001))
    flags: np.ndarray = np.empty((2, voltages.size))
    for sample, voltage in enumerate(voltages):
        model.v.v[:] = voltage
        model.Vcmp.check_var()
        model.s_update_var()
        flags[0, sample] = float(model.Volt_dip.v[0])
        values[variables['TerminalVoltagePu'].uid] = float(voltage)
        flags[1, sample] = -float(equation.eval_uid(values))
    assert np.array_equal(flags[0], np.array((1, 0, 0, 0, 0, 0, 1)))
    assert np.array_equal(flags[1], np.array((1, 1, 0, 0, 0, 1, 1)))
    pd.DataFrame(dict(voltage=voltages, andes_flag=flags[0], veragrid_flag=flags[1])).to_csv(
        destination / 'fault_thresholds.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4))
    positions: np.ndarray = np.arange(voltages.size)
    axes.scatter(positions - 0.08, flags[0], label='ANDES', marker='o')
    axes.scatter(positions + 0.08, flags[1], label='VeraGrid', marker='x')
    axes.set_xticks(positions, list(f'{voltage:g}' for voltage in voltages), rotation=30)
    axes.set(xlabel='Prescribed terminal voltage (pu)', ylabel='Voltage fault flag',
             title='REECA1 fault pickup at voltage boundaries')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'fault_thresholds.png', dpi=160)
    plt.close(figure)


if __name__ == '__main__':
    main()
else:
    pass
