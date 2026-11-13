"""Native AVR receiving inputs must not become duplicate Newton unknowns."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.enumerations import DynamicSimulationMode


@pytest.mark.parametrize('relative_path', [
    'native_options_pf2024/nine_bus_avr_pss.dgs',
    'native_options_pf2024/nine_bus_avr_amplidyne.dgs',
    'native_additional_pf2024/nine_bus_avr_mag_a.dgs',
    'native_additional_pf2024/nine_bus_avr_scpt.dgs',
])
def test_native_avr_held_inputs_have_one_storage_owner(relative_path):
    """Canonical held UIDs cannot also survive as graphical unknown declarations."""
    root = Path(__file__).resolve().parents[3]
    grid = dgs_to_circuit(str(root/'src/tests/data/grids/DGS'/relative_path),
                          use_dynamic_information=True,
                          dynamic_simulation_mode=DynamicSimulationMode.RMS)
    host = next(device for device in grid.generators if device.name == 'G2')
    blocks = host.rms_model.get_all_blocks()
    parameters = {variable.uid for block in blocks for variable in block.event_dict}
    algebraic = {variable.uid for block in blocks for variable in block.algebraic_vars}
    assert parameters.isdisjoint(algebraic)
    held_names = {variable.name for block in blocks for variable in block.event_dict}
    assert {'voel', 'vuel', 'usetp'} <= held_names
    assert any(block.state_vars for block in blocks if 'pss_' not in block.name)


@pytest.mark.parametrize('relative_path,scenario', [
    ('native_options_pf2024/nine_bus_avr_pss.dgs', 'mechanical_step'),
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
