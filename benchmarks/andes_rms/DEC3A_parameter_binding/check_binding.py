"""Check the DEC3A relay's threshold and delay parameter bindings."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_limiters.disc_exc_cont_ieee_dec3_a import DiscExcContIEEEDEC3AParameters, build_disc_exc_cont_i_e_e_e_d_e_c3_a_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Comparison, Const, Var
from VeraGridEngine.Utils.procedural_logic import PickupDropoffLogic


def main() -> None:
    """Inspect the actual relay expressions after changing event entries.

    :return: None.
    """
    plt.switch_backend('Agg')
    settings: DiscExcContIEEEDEC3AParameters = DiscExcContIEEEDEC3AParameters(vtmin=0.8, tdr=0.2)
    block: Block = build_disc_exc_cont_i_e_e_e_d_e_c3_a_template(VarFactory(), parameters=settings).block
    assert len(block.procedural_logic) == 1
    logic: PickupDropoffLogic = block.procedural_logic[0]
    assert isinstance(logic, PickupDropoffLogic)
    assert isinstance(logic.bool_expr, Comparison)
    assert isinstance(logic.bool_expr.rhs, Const)
    assert isinstance(logic.drop_delay_expr, Const)
    threshold: Var = next(var for var in block.event_dict if var.name.startswith('DiscExcContIEEEDEC3A.vtmin_'))
    delay: Var = next(var for var in block.event_dict if var.name.startswith('DiscExcContIEEEDEC3A.tdr_'))
    voltage: Var = block.in_vars[0]
    assigned: np.ndarray = np.linspace(0.6, 1.0, 81)
    pickup: np.ndarray = np.empty_like(assigned)
    delay_used: np.ndarray = np.empty_like(assigned)
    for sample in range(assigned.size):
        block.event_dict[threshold] = Const(float(assigned[sample]))
        block.event_dict[delay] = Const(float(assigned[sample]))
        values: dict[int, float] = dict([(voltage.uid, 0.75), (threshold.uid, float(assigned[sample])),
                                        (delay.uid, float(assigned[sample]))])
        pickup[sample] = float(logic.bool_expr.lhs.eval_uid(values) < logic.bool_expr.rhs.eval_uid(values))
        delay_used[sample] = float(logic.drop_delay_expr.eval_uid(values))
    assert np.allclose(pickup, 1.0)
    assert np.allclose(delay_used, 0.2)
    pd.DataFrame(dict(assigned_canonical_value=assigned, actual_pickup=pickup,
                      actual_drop_delay=delay_used)).to_csv(
        Path(__file__).resolve().parent / 'binding_sweep.csv', index=False,
    )
    figure, axes = plt.subplots(figsize=(8, 4.5))
    axes.plot(assigned, pickup, label='Pickup at voltage 0.75 pu')
    axes.plot(assigned, delay_used, label='Relay drop delay (s)')
    axes.set(xlabel='Assigned canonical threshold and delay', ylabel='Built expression value',
             title='DEC3A relay uses construction-time constants')
    axes.grid(True)
    axes.legend()
    figure.tight_layout()
    figure.savefig(Path(__file__).resolve().parent / 'binding_sweep.png', dpi=160)
    plt.close(figure)
    print('After changing registered entries: pickup remains true; delay remains 0.2 s.')


if __name__ == '__main__':
    main()
else:
    pass
