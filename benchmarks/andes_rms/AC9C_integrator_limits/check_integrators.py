"""Inspect AC9C PID and field-current PI integral behavior at output limits."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.ac9c_pid import build_ac9c_pid_template, Ac9cPidSettings
from VeraGridEngine.Templates.Rms.excitation_systems.ac9c_current_regulator import build_ac9c_current_regulator_template, Ac9cCurrentRegulatorSettings
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Sweep integral memories with a positive held input error.

    :return: None.
    """
    plt.switch_backend('Agg')
    blocks: tuple[Block, ...] = (
        build_ac9c_pid_template(VarFactory(), settings=Ac9cPidSettings(
            kpr=1.0, kir=1.0, kdr=0.0, tdr=0.0, vpidmin=-1.0, vpidmax=1.0,
        )).block,
        build_ac9c_current_regulator_template(VarFactory(), settings=Ac9cCurrentRegulatorSettings(
            kpa=1.0, kia=1.0, vamin=-1.0, vamax=1.0,
        )).block,
    )
    memories: np.ndarray = np.linspace(0.0, 2.0, 201)
    outputs: np.ndarray = np.empty((memories.size, 2))
    rates: np.ndarray = np.empty_like(outputs)
    for index, block in enumerate(blocks):
        assert len(block.state_eqs) == 1 and len(block.algebraic_eqs) == 1
        derivative: Expr = block.state_eqs[0]
        residual: Expr = block.algebraic_eqs[0]
        variables: dict[str, Var] = dict()
        for equation in (derivative, residual):
            for variable in equation.get_vars():
                variables[variable.name.rsplit('_', 1)[0]] = variable
        values: dict[int, float] = dict((v.uid, 0.0) for v in variables.values())
        for name, variable in variables.items():
            if name in ('KPR', 'KIR', 'KPA', 'KIA'):
                values[variable.uid] = 1.0
            elif name in ('VPIDMAX', 'VAMAX'):
                values[variable.uid] = 1.0
            elif name in ('VPIDMIN', 'VAMIN'):
                values[variable.uid] = -1.0
            elif name in ('VoltageErrorPu', 'GatedCurrentErrorPu'):
                values[variable.uid] = 0.5
            else:
                pass
        memory: Var = block.state_vars[0]
        for sample in range(memories.size):
            values[memory.uid] = float(memories[sample])
            outputs[sample, index] = -float(residual.eval_uid(values))
            rates[sample, index] = float(derivative.eval_uid(values))
    assert np.allclose(outputs, np.minimum(memories[:, None] + 0.5, 1.0))
    assert np.allclose(rates, 0.5)
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(memory=memories, pid_output=outputs[:, 0], pid_rate=rates[:, 0],
                      current_pi_output=outputs[:, 1], current_pi_rate=rates[:, 1])).to_csv(
        destination / 'integrator_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(memories, outputs[:, 0], label='Both built outputs')
    axes.plot(memories, rates[:, 0], label='Both integral derivatives')
    axes.axvline(0.5, color='grey', linestyle='--', label='Output reaches upper limit')
    axes.set(xlabel='Integral memory', ylabel='Output / derivative',
             title='AC9C regulators: held error 0.5 and upper output 1')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(destination / 'integrator_sweep.png', dpi=160)
    plt.close(figure)
    print('At memory 2: output', outputs[-1].tolist(), 'derivatives', rates[-1].tolist())


if __name__ == '__main__':
    main()
else:
    pass
