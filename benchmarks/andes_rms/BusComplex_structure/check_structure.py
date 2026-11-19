"""Inspect the voltage coordinates owned by the complex bus template."""
from pathlib import Path

import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.buses.bus_complex_rms_template import BusComplexRmsTemplate
from VeraGridEngine.Utils.Symbolic.block import Block, VarPowerFlowReferenceType
from VeraGridEngine.Utils.Symbolic.symbolic import Var


def main() -> None:
    """Save the local voltage ownership and assert the observed interface.

    :return: None.
    """
    block: Block = BusComplexRmsTemplate(VarFactory()).block
    complex_voltage: Var = block.external_mapping[VarPowerFlowReferenceType.V_complex]
    real_voltage: Var = block.external_mapping[VarPowerFlowReferenceType.Vr]
    imaginary_voltage: Var = block.external_mapping[VarPowerFlowReferenceType.Vi]
    # Inspect only this template; a host may provide additional bindings.
    variables: tuple[Var, Var, Var] = (complex_voltage, real_voltage, imaginary_voltage)
    is_owned: list[bool] = list(variable in block.algebraic_vars for variable in variables)
    assert is_owned == [False, True, True]
    assert len(block.algebraic_eqs) == 0
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(variable=list(variable.name for variable in variables),
                      local_algebraic_variable=is_owned)).to_csv(destination / 'coordinates.csv', index=False)


if __name__ == '__main__':
    main()
else:
    pass
