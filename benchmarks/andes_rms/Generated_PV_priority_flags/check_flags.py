"""Inspect current-priority flag dependencies in generated PV graphs."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.solar_pv_generation.pvcurrentsourcebnoplantcontrol import build_pvcurrentsourcebnoplantcontrol_template
from VeraGridEngine.Templates.Rms.solar_pv_generation.pvvoltagesourceanoplantcontrol import build_pvvoltagesourceanoplantcontrol_template
from VeraGridEngine.Templates.Rms.solar_pv_generation.pvvoltagesourcebnoplantcontrol import build_pvvoltagesourcebnoplantcontrol_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Save direct state, algebraic and event-expression priority-flag uses.

    :return: None.
    """
    plt.switch_backend('Agg')
    blocks: tuple[Block, ...] = (
        build_pvcurrentsourcebnoplantcontrol_template(VarFactory()).block,
        build_pvvoltagesourceanoplantcontrol_template(VarFactory()).block,
        build_pvvoltagesourcebnoplantcontrol_template(VarFactory()).block,
    )
    rows: list[tuple[str, str, int, int, int]] = list()
    for block in blocks:
        flags: list[Var] = [v for v in block.event_dict if 'PQFlag_' in v.name]
        assert len(flags) == 3
        for flag in flags:
            counts: list[int] = list()
            for equations in (block.state_eqs, block.algebraic_eqs, list(block.event_dict.values())):
                equations_typed: list[Expr] = equations
                count: int = sum(flag.uid in {v.uid for v in equation.get_vars()} for equation in equations_typed)
                counts.append(count)
            assert counts == [0, 0, 0]
            rows.append((block.name, flag.name, counts[0], counts[1], counts[2]))
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(rows, columns=['model', 'flag', 'state_uses', 'algebraic_uses', 'event_expression_uses']).to_csv(
        destination / 'priority_dependencies.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 3.5))
    positions: np.ndarray = np.arange(3)
    axes.bar(positions - 0.18, np.full(3, 3), width=0.36, label='Registered PQ flags')
    axes.bar(positions + 0.18, np.zeros(3), width=0.36, label='Flags referenced by equations/events')
    axes.set_xticks(positions, labels=['Current source B', 'Voltage source A', 'Voltage source B'])
    axes.set(ylabel='Flag count', ylim=(0, 4), title='Generated PV current-priority flag dependencies')
    axes.legend()
    axes.grid(True, axis='y')
    figure.tight_layout()
    figure.savefig(destination / 'priority_dependencies.png', dpi=160)
    plt.close(figure)
    print('Three priority symbols per model; no direct equation or event-expression uses.')


if __name__ == '__main__':
    main()
else:
    pass
