"""Native AVR receiving inputs must not become duplicate Newton unknowns."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import BinOp, Expr, Var, get_expression_vars
from VeraGridEngine.enumerations import DynamicSimulationMode


@pytest.mark.parametrize('relative_path', [
    'native_additional_pf2024/nine_bus_avr_mag_a.dgs',
    'native_additional_pf2024/nine_bus_avr_scpt.dgs',
])
def test_native_avr_held_inputs_have_one_storage_owner(relative_path: str) -> None:
    """Require retained or equation-driven AVR inputs with consistent storage.

    :param relative_path: Native DGS fixture relative to the DGS data directory.
    :return: None.
    """
    root: Path = Path(__file__).resolve().parents[3]
    grid: MultiCircuit = dgs_to_circuit(str(root/'src/tests/data/grids/DGS'/relative_path),
                          use_dynamic_information=True,
                          dynamic_simulation_mode=DynamicSimulationMode.RMS)
    host: Generator = next(device for device in grid.generators if device.name == 'G2')
    blocks: list[Block] = host.rms_model.get_all_blocks()
    # Retained signals must not also allocate algebraic unknowns.
    parameters: set[int] = set(variable.uid for block in blocks
                               for collection in (block.event_dict, block.parameters, block.mode_dict)
                               for variable in collection)
    algebraic: set[int] = set(variable.uid for block in blocks for variable in block.algebraic_vars)
    assert parameters.isdisjoint(algebraic)

    # Only executable producers count: declarations and initial conditions do
    # not determine a signal during time integration. Match consumers by UID.
    produced: set[int] = set(variable.uid for block in blocks for variable in block.state_vars)
    block: Block
    equation: Expr
    for block in blocks:
        for equation in block.algebraic_eqs:
            if isinstance(equation, BinOp) and equation.op == '-' and isinstance(equation.left, Var):
                dependencies: set[int] = set(variable.uid for variable in get_expression_vars(equation.right))
                if equation.left.uid not in dependencies:
                    produced.add(equation.left.uid)
                else:
                    pass
            else:
                pass

    # Resolve the fixture's AVR ports independently of their storage category.
    # Each signal must retain one identity and have a runtime source.
    signal_name: str
    for signal_name in ('voel', 'vuel', 'usetp'):
        signal_uids: set[int] = set(variable.uid for block in blocks
                                    for collection in (block.in_vars, block.init_eqs, block.event_dict,
                                                       block.parameters, block.mode_dict)
                                    for variable in collection if variable.name == signal_name)
        assert len(signal_uids) == 1, (signal_name, 'missing or inconsistent AVR signal identity', signal_uids)
        assert signal_uids.issubset(parameters | produced), (
            signal_name, 'AVR input has no retained value or defining runtime equation', signal_uids,
        )
        # Runtime duplication must preserve the parameter identity inside inc()
        # expressions, even after unused frame aliases have been removed.
        initialization_reference_uids: set[int] = set(
            variable.uid for block in blocks for expression in block.init_eqs.values()
            for variable in get_expression_vars(expression) if variable.name == signal_name)
        assert initialization_reference_uids.issubset(signal_uids), (
            signal_name, 'AVR initialization references a different signal identity', initialization_reference_uids,
        )
    assert any(block.state_vars for block in blocks if 'pss_' not in block.name)


@pytest.mark.parametrize('relative_path,scenario', [
    ('native_additional_pf2024/nine_bus_avr_mag_a.dgs', 'excitation_step'),
    ('native_additional_pf2024/nine_bus_avr_scpt.dgs', 'cleared_fault'),
])
def test_native_elmsym_disturbance_finishes(relative_path, scenario, tmp_path):
    """Real exports that initialized but failed on disturbance must finish unchanged tolerances."""
    root = Path(__file__).resolve().parents[3]
    script = root/'trunk/power_factory_validation/elmsym_validation_20261110/validate_elmsym.py'
    spec = importlib.util.spec_from_file_location('elmsym_disturbance_validation', script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.run(root/'src/tests/data/grids/DGS'/relative_path,
                        scenario, .001, tmp_path)
    assert result['passed'], result
    assert result['compiled_storage_conflicts'] == 0
    assert result['final_time_s'] == pytest.approx(.5)
    assert result['states'] >= 21
    assert result['nonzero_response']
