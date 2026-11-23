"""Inspect current-priority flag dependencies in generated wind and battery graphs."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.battery_energy_storage.besscbcurrentsourcenoplantcontrol import build_besscbcurrentsourcenoplantcontrol_template
from VeraGridEngine.Templates.Rms.wind_generation.wt4acurrentsource import build_wt4acurrentsource_template
from VeraGridEngine.Templates.Rms.wind_generation.wt4bcurrentsource import build_wt4bcurrentsource_template
from VeraGridEngine.Templates.Rms.wind_generation.wtg4acurrentsource import build_wtg4acurrentsource_template
from VeraGridEngine.Templates.Rms.wind_generation.wtg4bcurrentsource import build_wtg4bcurrentsource_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Save direct state, algebraic and event-expression priority-flag uses.

    :return: None.
    """
    plt.switch_backend('Agg')
    blocks: tuple[Block, ...] = (
        build_wt4acurrentsource_template(VarFactory()).block,
        build_wt4bcurrentsource_template(VarFactory()).block,
        build_wtg4acurrentsource_template(VarFactory()).block,
        build_wtg4bcurrentsource_template(VarFactory()).block,
        build_besscbcurrentsourcenoplantcontrol_template(VarFactory()).block,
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
    positions: np.ndarray = np.arange(5)
    axes.bar(positions - 0.18, np.full(5, 3), width=0.36, label='Registered PQ flags')
    axes.bar(positions + 0.18, np.zeros(5), width=0.36, label='Flags referenced by equations/events')
    axes.set_xticks(positions, labels=['WT4A', 'WT4B', 'WTG4A', 'WTG4B', 'BESS'])
    axes.set(ylabel='Flag count', ylim=(0, 4), title='Generated wind and BESS current-priority flags')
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
