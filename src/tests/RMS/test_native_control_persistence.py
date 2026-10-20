# SPDX-License-Identifier: MPL-2.0
"""Verify native control equations and signal ports survive declarative persistence."""
from __future__ import annotations

import json
import numpy as np
import pytest

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.international_standards import build_international_standard_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const
from VeraGridEngine.enumerations import InternationalStandardModel


@pytest.mark.parametrize('model',(InternationalStandardModel.GAST,InternationalStandardModel.IEESGO,
    InternationalStandardModel.STAB1,InternationalStandardModel.STAB2A,InternationalStandardModel.STAB3,
    InternationalStandardModel.STAB4,InternationalStandardModel.STABNI,InternationalStandardModel.COMP,
    InternationalStandardModel.COMPCC,InternationalStandardModel.CCOMP4A,InternationalStandardModel.REMCMP,
    InternationalStandardModel.MNLEX1,InternationalStandardModel.MNLEX2,InternationalStandardModel.MNLEX3,
    InternationalStandardModel.EXST2,InternationalStandardModel.GENTRA,InternationalStandardModel.SCRX,
    InternationalStandardModel.IEEET1,InternationalStandardModel.IEEEX1,InternationalStandardModel.ESDC1A,
    InternationalStandardModel.ESDC2A,InternationalStandardModel.EXDC2,InternationalStandardModel.GENROE,
    InternationalStandardModel.IEEET2,InternationalStandardModel.IEEEX2,InternationalStandardModel.IEEX2A))
def test_native_control_graph_round_trip(model: InternationalStandardModel) -> None:
    """Restore actual states, expressions, initializers and ports through native JSON data."""
    source: Block = build_international_standard_template(model,VarFactory(),'persistent_control').block
    payload: dict[str,object] = json.loads(json.dumps(source.to_dict()))
    restored: Block = Block.parse(payload)
    assert json.loads(json.dumps(restored.to_dict())) == payload
    assert len(restored.state_vars) == len(source.state_vars)
    assert tuple(variable.uid for variable in restored.in_vars) == tuple(variable.uid for variable in source.in_vars)
    assert tuple(variable.uid for variable in restored.out_vars) == tuple(variable.uid for variable in source.out_vars)
    assert [str(equation) for equation in restored.state_eqs] == [str(equation) for equation in source.state_eqs]
    assert [str(equation) for equation in restored.algebraic_eqs] == [str(equation) for equation in source.algebraic_eqs]
    assert all(np.isfinite(value.value) for value in restored.event_dict.values() if isinstance(value,Const))
