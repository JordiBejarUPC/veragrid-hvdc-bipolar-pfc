"""Inspect external mappings in the built complex-line template."""
from pathlib import Path

import pandas as pd

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.line.line_complex_rms_template import get_line_complex_rms_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var
from VeraGridEngine.enumerations import VarPowerFlowReferenceType


def main() -> None:
    """Save external mapping targets and whether equations define them.

    :return: None.
    """
    block: Block = get_line_complex_rms_template(VarFactory()).block
    equation_uids: set[int] = set()
    for equation in block.algebraic_eqs:
        for variable in equation.get_vars():
            equation_uids.add(variable.uid)
    inputs: set[int] = {variable.uid for variable in block.in_vars}
    unknowns: set[int] = {variable.uid for variable in block.algebraic_vars}
    rows: list[tuple[str, str, bool, bool, bool]] = list()
    for key, target in block.external_mapping.items():
        assert isinstance(target, Var)
        rows.append((str(key), target.name, target.uid in inputs,
                     target.uid in unknowns, target.uid in equation_uids))
    from_complex: Var = block.external_mapping[VarPowerFlowReferenceType.Vf_complex]
    to_complex: Var = block.external_mapping[VarPowerFlowReferenceType.Vt_complex]
    assert from_complex.name == 'If_complex' and to_complex.name == 'It_complex'
    assert from_complex.uid not in equation_uids and to_complex.uid not in equation_uids
    assert block.external_mapping[VarPowerFlowReferenceType.Sf_complex].name == 'Pf'
    assert block.external_mapping[VarPowerFlowReferenceType.St_complex].name == 'Pt'
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(rows, columns=['external_key', 'target', 'input', 'algebraic_unknown', 'in_equations']).to_csv(
        destination / 'external_mapping.csv', index=False,
    )
    print('Complex voltage mapping targets are not in the built residuals:', from_complex.name, to_complex.name)


if __name__ == '__main__':
    main()
else:
    pass
