"""Check the ELIN1 construction branch around zero current-controller gain."""
from pathlib import Path

import numpy as np
import pandas as pd

from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.excitation_systems.exc_elin1 import build_exc_e_l_i_n1_template, ExcELIN1Parameters


def main() -> None:
    """Construct representative zero and nonzero VPI variants and save outcomes.

    :return: None.
    """
    gains: np.ndarray = np.array([-1.0, -0.01, 0.0, 0.01, 1.0])
    outcomes: list[str] = list()
    details: list[str] = list()
    for gain in gains:
        try:
            template: RmsModelTemplate = build_exc_e_l_i_n1_template(
                VarFactory(), parameters=ExcELIN1Parameters(vpi=float(gain)),
            )
            outcomes.append('constructed')
            details.append(str(len(template.block.state_vars)))
        except UnboundLocalError as error:
            outcomes.append('UnboundLocalError')
            details.append(str(error))
    assert outcomes == ['constructed', 'constructed', 'UnboundLocalError', 'constructed', 'constructed']
    destination: Path = Path(__file__).resolve().parent
    pd.DataFrame(dict(vpi=gains, result=outcomes, state_count_or_error=details)).to_csv(
        destination / 'construction_results.csv', index=False,
    )
    print(pd.read_csv(destination / 'construction_results.csv').to_string(index=False))


if __name__ == '__main__':
    main()
else:
    pass
