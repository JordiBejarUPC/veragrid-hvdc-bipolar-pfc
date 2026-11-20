"""Inspect retained procedural controls in the IEC Type 3 composite."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.wind_generation.iec_type3_wind_turbine_rms_template import get_iec_type3_wind_turbine_rms_template
from VeraGridEngine.Templates.Rms.renewable_controls.wt2_active_stall_chain import build_wt2_active_stall_chain
from VeraGridEngine.Templates.Rms.wind_generation.wind_cont_p_type3_iec import build_wind_cont_p_type3_i_e_c_template
from VeraGridEngine.Templates.Rms.wind_generation.wind_cont_q_iec import build_wind_cont_q_i_e_c_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Expr, Var


def main() -> None:
    """Compare component procedural entries with the materialized composite.

    :return: None.
    """
    plt.switch_backend('Agg')
    active: Block = build_wind_cont_p_type3_i_e_c_template(
        VarFactory(), omegap_curve=((0.0, 0.8), (1.0, 1.0)),
    ).block
    reactive: Block = build_wind_cont_q_i_e_c_template(VarFactory()).block
    composite: Block = get_iec_type3_wind_turbine_rms_template(VarFactory()).block
    stall: Block = build_wt2_active_stall_chain(VarFactory()).block
    counts: np.ndarray = np.array([len(active.procedural_logic), len(reactive.procedural_logic),
                                   len(composite.procedural_logic), len(stall.procedural_logic)], dtype=int)
    assert np.array_equal(counts, np.array([4, 3, 0, 1])) and not composite.children
    runtime_uids: set[int] = set()
    for equations in (composite.state_eqs, composite.algebraic_eqs):
        equation: Expr
        for equation in equations:
            variable: Var
            for variable in equation.get_vars():
                runtime_uids.add(variable.uid)
    present: np.ndarray = np.array([v.uid in runtime_uids for v in composite.in_vars], dtype=bool)
    names: list[str] = [v.name for v in composite.in_vars]
    assert not present[next(i for i, name in enumerate(names) if name.startswith('PwtRefPu_'))]
    assert not present[next(i for i, name in enumerate(names) if name.startswith('FreezePu_'))]
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(block=['P controller', 'Q controller', 'Type 3 composite', 'WT2 stall chain'], procedural_entries=counts)).to_csv(
        destination / 'procedural_counts.csv', index=False,
    )
    pd.DataFrame(dict(composite_input=names, used_in_state_or_algebraic_equation=present)).to_csv(
        destination / 'input_dependencies.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(7, 4))
    axes.bar(['P controller', 'Q controller', 'Type 3 composite', 'WT2 stall chain'], counts)
    axes.set(ylabel='Procedural entries', title='Component and assembly procedural entries')
    axes.tick_params(axis='x', labelrotation=12)
    axes.set_yticks(np.arange(5))
    axes.grid(True, axis='y')
    figure.tight_layout()
    figure.savefig(destination / 'procedural_counts.png', dpi=160)
    plt.close(figure)
    print('Procedural entry counts:', counts.tolist())


if __name__ == '__main__':
    main()
else:
    pass
