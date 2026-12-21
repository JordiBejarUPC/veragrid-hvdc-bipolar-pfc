# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Regression evidence for native equipment and composite interfaces."""

from VeraGridEngine.IO.dgs.parser.dynamics.models.dynamic_model_import import build_dgs_dynamic_model_import_bundle


from pathlib import Path
import pytest


DATA = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('filename', ['bess_base.dgs', 'nine_bus_avr_pss.dgs', 'nine_bus_avr_amplidyne.dgs'])
def test_native_catalogue_assembly_has_no_diagnostics(filename):
    bundle, logger = build_dgs_dynamic_model_import_bundle(str(DATA / filename))
    assert any(entry.is_importable() for entry in bundle.get_entries())
    assert not logger.entries


def test_bess_network_import_reports_unsupported_contract_without_crashing():
    from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
    from VeraGridEngine.enumerations import DynamicSimulationMode
    from VeraGridEngine.basic_structures import Logger
    logger = Logger()
    grid = dgs_to_circuit(str(DATA / 'bess_base.dgs'), use_dynamic_information=True,
                          dynamic_simulation_mode=DynamicSimulationMode.RMS, logger_=logger)
    assert grid.buses
    assert any('unsupported RMS equipment model' in entry.msg for entry in logger.entries)
    assert not any(device.active for device in grid.vsc_devices)


@pytest.mark.parametrize('filename', ['nine_bus_avr_pss.dgs', 'nine_bus_avr_amplidyne.dgs'])
def test_native_avr_assigns_machine_and_keeps_bus_voltage_external(filename):
    from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
    from VeraGridEngine.enumerations import DynamicSimulationMode, VarPowerFlowReferenceType as Ref
    grid = dgs_to_circuit(str(DATA / filename), use_dynamic_information=True,
                          dynamic_simulation_mode=DynamicSimulationMode.RMS)
    host = next(device for device in grid.generators if device.name == 'G2')
    assert grid.fBase == 60.0
    block = host.rms_template.block
    assert host.rms_template.name == 'Plant_G2'
    assert {Ref.Vm, Ref.Va} <= {v.ref for v in block.in_vars}
    terminal_uid = block.external_mapping[Ref.Vm].uid
    for child in block.get_all_blocks():
        assert terminal_uid not in {v.uid for v in child.algebraic_vars}
    held_power = next(v for v in block.event_dict if v.name == 'pt')
    # Template normalization moves event initialization to its unique owner.
    from VeraGridEngine.Utils.Symbolic.symbolic import get_expression_vars
    assert get_expression_vars(block.event_dict[held_power])
    assert held_power.uid not in {v.uid for v in block.in_vars}


def test_native_avr_parent_initialization_owns_executable_child_states():
    from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
    from VeraGridEngine.enumerations import DynamicSimulationMode
    grid=dgs_to_circuit(str(DATA/'nine_bus_avr_pss.dgs'),use_dynamic_information=True,
                         dynamic_simulation_mode=DynamicSimulationMode.RMS)
    machine=next(d for d in grid.generators if d.name=='G2').rms_model
    avr=next(b for b in machine.get_all_blocks() if b.name=='avr_IEEET1S')
    initial_uids={v.uid for v in avr.init_eqs}
    child_states=[v for b in avr.get_all_blocks() for v in b.state_vars]
    assert len(child_states)==4
    assert {v.uid for v in child_states}<=initial_uids
