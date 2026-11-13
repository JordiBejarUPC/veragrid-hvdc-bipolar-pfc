"""Native AVR receiving inputs must not become duplicate Newton unknowns."""
from __future__ import annotations

from pathlib import Path
from typing import Any
from enum import Enum

import pytest
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.Devices.Injections.generator import Generator
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.enumerations import DynamicSimulationMode
from trunk.power_factory_validation.elmsym_validation_20261110.validate_elmsym import run


class SynchronousScenario(Enum):
    """Legacy scenario names passed to the standalone validation harness."""

    MechanicalStep = 'mechanical_step'
    ExcitationStep = 'excitation_step'
    ClearedFault = 'cleared_fault'


@pytest.mark.parametrize('relative_path', [
    'trunk/native_options_pf2024/nine_bus_avr_pss.dgs',
    'trunk/native_options_pf2024/nine_bus_avr_amplidyne.dgs',
    'src/tests/data/grids/DGS/native_additional_pf2024/nine_bus_avr_mag_a.dgs',
    'src/tests/data/grids/DGS/native_additional_pf2024/nine_bus_avr_scpt.dgs',
])
def test_native_avr_held_inputs_have_one_storage_owner(relative_path: str) -> None:
    """Canonical held UIDs cannot also survive as graphical unknown declarations.

    :param relative_path: Fixture path from the repository root.
    :return: None.
    """
    root: Path = Path(__file__).resolve().parents[3]
    grid: MultiCircuit = dgs_to_circuit(str(root/relative_path),
                          use_dynamic_information=True,
                          dynamic_simulation_mode=DynamicSimulationMode.RMS)
    host: Generator = next(device for device in grid.generators if device.name == 'G2')
    blocks: list[Block] = host.rms_model.get_all_blocks()
    parameters: set[int] = set(variable.uid for block in blocks for variable in block.event_dict)
    algebraic: set[int] = set(variable.uid for block in blocks for variable in block.algebraic_vars)
    assert parameters.isdisjoint(algebraic)
    held_names: set[str] = set(variable.name for block in blocks for variable in block.event_dict)
    assert {'voel', 'vuel', 'usetp'} <= held_names
    assert any(block.state_vars for block in blocks if 'pss_' not in block.name)


@pytest.mark.parametrize('relative_path,scenario', [
    ('trunk/native_options_pf2024/nine_bus_avr_pss.dgs', SynchronousScenario.MechanicalStep),
    ('src/tests/data/grids/DGS/native_additional_pf2024/nine_bus_avr_mag_a.dgs', SynchronousScenario.ExcitationStep),
    ('src/tests/data/grids/DGS/native_additional_pf2024/nine_bus_avr_scpt.dgs', SynchronousScenario.ClearedFault),
])
def test_native_elmsym_disturbance_finishes(relative_path: str, scenario: SynchronousScenario, tmp_path: Path) -> None:
    """Require physical response and completion at unchanged solver tolerances.

    :param relative_path: Fixture path from the repository root.
    :param scenario: Physical disturbance selected for the native model.
    :param tmp_path: Isolated trajectory output directory.
    :return: None.
    """
    root: Path = Path(__file__).resolve().parents[3]
    result: dict[str, Any] = run(root/relative_path, scenario.value, .001, tmp_path)
    assert result['passed'], result
    assert result['compiled_storage_conflicts'] == 0
    assert result['final_time_s'] == pytest.approx(.5)
    assert result['states'] >= 21
    assert result['nonzero_response']
