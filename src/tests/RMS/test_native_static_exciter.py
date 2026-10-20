# SPDX-License-Identifier: MPL-2.0
"""Compound-source rectifier behavior and bounded static-exciter dynamics."""
from __future__ import annotations

import numpy as np
import pytest

from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.international_standards import build_international_standard_template
from VeraGridEngine.Templates.Rms.international_standards.excitation_systems.exst2 import build_exst2_template
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Const
from VeraGridEngine.enumerations import InternationalStandardModel
from tests.RMS.test_native_turbine_governors import initialized_values, evaluate_controller


def test_compound_exciter_initial_field_balance() -> None:
    """The actual bridge supply determines regulator and voltage-reference initialization."""
    block: Block = build_international_standard_template(InternationalStandardModel.EXST2,VarFactory(),'static').block
    values: dict[int,float] = initialized_values(block)
    assert len(block.state_vars) == 4
    assert len(block.algebraic_vars) == len(block.algebraic_eqs)
    np.testing.assert_allclose([equation.eval_uid(values) for equation in block.state_eqs],0,atol=1e-12)
    np.testing.assert_allclose([equation.eval_uid(values) for equation in block.algebraic_eqs],0,atol=1e-12)
    assert values[block.out_vars[0].uid] == 1.0


@pytest.mark.parametrize('loading,bridge',((-.1,1.0),(0,1.0),(.2,.8846),(.433,.750159),
    (.5,np.sqrt(.5)),(.75,.433),(.9,.1732),(1.0,0.0),(1.2,0.0)))
def test_rectifier_loading_regions_drive_field_equation(loading: float,bridge: float) -> None:
    """All five rectifier regions, including exact boundaries, act on the field integrator."""
    block: Block = build_exst2_template(VarFactory(),commutation_gain=1.0).block
    # Unit loading gain makes exact branch-boundary inputs survive floating-point evaluation.
    block.init_eqs[block.in_vars[7]] = Const(.1)
    values: dict[int,float] = initialized_values(block)
    values[block.in_vars[7].uid] = loading
    states: np.ndarray = np.asarray([values[variable.uid] for variable in block.state_vars])
    derivative, output = evaluate_controller(block,values,states,1.0)
    assert derivative[-1] == pytest.approx((states[-2]*bridge-1)/.5,abs=1e-12)
    assert output == 1


def test_collapsed_compound_supply_remains_finite() -> None:
    """A zero potential produces zero bridge voltage without singular loading arithmetic."""
    block: Block = build_exst2_template(VarFactory()).block
    values: dict[int,float] = initialized_values(block)
    values[block.in_vars[3].uid] = 0
    values[block.in_vars[4].uid] = 0
    states: np.ndarray = np.asarray([values[variable.uid] for variable in block.state_vars])
    derivative, output = evaluate_controller(block,values,states,1.0)
    assert np.all(np.isfinite(derivative))
    assert derivative[-1] == pytest.approx(-2)
    assert output == 1
    # The symbolic norm derivative must also remain usable by Newton at zero.
    potential_equation = next(equation for variable,equation in zip(block.algebraic_vars,block.algebraic_eqs)
        if variable.name.startswith('PotentialPu_'))
    assert np.isfinite(potential_equation.diff(block.in_vars[3]).eval_uid(values))


def test_independent_supply_and_zero_lag_structures() -> None:
    """A declared independent source stays at unity when terminal voltage collapses."""
    block: Block = build_exst2_template(VarFactory(),transducer_time=0,regulator_time=0,
        potential_gain=0,current_gain=0).block
    values: dict[int,float] = initialized_values(block)
    assert len(block.state_vars) == 2
    values[block.in_vars[3].uid] = 0
    values[block.in_vars[4].uid] = 0
    states: np.ndarray = np.asarray([values[variable.uid] for variable in block.state_vars])
    derivative, output = evaluate_controller(block,values,states,1.0)
    np.testing.assert_allclose(derivative,0,atol=1e-12)
    assert output == 1
