# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""Coupled BESS native-export cases moved out of src/tests: the export is IP-restricted and src/tests never reads trunk/.

Moved unchanged from test_dgs_initialization_contract_fixes.py (5 tests), test_dgs_current_meter_units.py (1) and
test_dgs_additional_runtime.py (the bess_coupled_converter parametrization of
test_other_native_models_do_not_hold_solved_control_signals); only the data path now points at this folder.
Run explicitly, like the other tests of this folder.
"""

from VeraGridEngine.IO.dgs.devices.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.parser.bindings.dgs_dynamic_connections import DgsRelationKind, DgsVariableCategory, build_dynamic_connection_map
from VeraGridEngine.IO.dgs.parser.bindings.dgs_rms_measurement_binding import build_current_alias_expressions
from VeraGridEngine.IO.dgs.parser.blocks.dgs_to_blocks import DgsGraphicalInitialization, DgsSlotSignalDirection, build_standalone_blkdef_block_from_parsed_block, extract_elmcomp_direct_instances, extract_root_slot_block_graphical_tree, internalize_initialized_dgs_slot_inputs, parse_dgs_block_definitions_from_circuit
from VeraGridEngine.IO.dgs.parser.dynamics.models.dynamic_model_import import DynamicModelImport, _DgsRmsMeasurementSpec, native_meter_output_aliases


import math
from pathlib import Path

import pytest
from VeraGridEngine.Devices.Branches.vsc import VSC
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit



from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
import VeraGridEngine.IO.dgs.devices as dgs_dev


from VeraGridEngine.Templates.Rms.buses.bus_rms_template import initialize_bus_rms
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var

from VeraGridEngine.enumerations import VarPowerFlowReferenceType, DynamicSimulationMode, RmsPhysicalMeterKind
from VeraGridEngine.basic_structures import Logger

DATA = Path(__file__).resolve().parents[1]


def test_native_scalar_ordinals_normalize_semicolon_cell_without_losing_pins():
    source = DgsCircuit()
    source.parse_dgs(str(DATA / 'bess_coupled_converter.dgs'))
    root = next(root for root in source.elmcomps if root.loc_name == 'Grid Forming Converter')
    entries = extract_elmcomp_direct_instances(source, root)
    capability = next(entry for entry in entries if entry.slot_name == 'Capb_block')
    assert len(capability.get_slot_signal_groups(DgsSlotSignalDirection.Input)) == 1
    connections = build_dynamic_connection_map(source)
    inputs = sorted((v for v in connections.variables
                     if v.instance_path == (root.ID, capability.element_id)
                     and v.category == DgsVariableCategory.INPUT), key=lambda v: v.position)
    assert inputs[9].name == 'FRT_pos_flag' and inputs[10].name == 'FRT_neg_flag'
    assert len(inputs) == 14


def test_native_bess_phase_current_channels_follow_pin_ordinals_and_converter_sign():
    source = DgsCircuit()
    source.parse_dgs(str(DATA / 'bess_coupled_converter.dgs'))
    channels = native_meter_output_aliases(source, '951')
    assert channels == {'iar': 'ir_A', 'iai': 'ii_A', 'ibr': 'ir_B',
                        'ibi': 'ii_B', 'icr': 'ir_C', 'ici': 'ii_C'}
    circuit = MultiCircuit()
    bus = Bus(name='AC terminal', Vnom=33.)
    initialize_bus_rms(bus, circuit.var_factory)
    converter = VSC(bus_to=bus)
    active = circuit.var_factory.add_var('Pt')
    reactive = circuit.var_factory.add_var('Qt')
    converter.rms_model.external_mapping.update({VarPowerFlowReferenceType.Pt: active,
                                                 VarPowerFlowReferenceType.Qt: reactive})
    meter = dgs_dev.StaImea()
    meter.i_mode = 0
    expressions = build_current_alias_expressions(
        meter, list(channels), bus, converter, 0, 100., output_channels=channels)
    values = {active.uid: .8, reactive.uid: .3,
              bus.rms_model.external_mapping[VarPowerFlowReferenceType.Vm].uid: 1.,
              bus.rms_model.external_mapping[VarPowerFlowReferenceType.Va].uid: 0.}
    measured = {name: expr.eval_uid(values) for name, expr in expressions.items()}
    scale = 100./(math.sqrt(3.)*33.)
    assert measured['iar'] == pytest.approx(-.8*scale)
    assert measured['iai'] == pytest.approx(.3*scale)
    assert measured['ibr'] == pytest.approx((.4 + .3*math.sqrt(3.)/2.)*scale)
    assert measured['ibi'] == pytest.approx((.8*math.sqrt(3.)/2. - .15)*scale)
    assert sum(measured[name] for name in ('iar', 'ibr', 'icr')) == pytest.approx(0.)
    assert sum(measured[name] for name in ('iai', 'ibi', 'ici')) == pytest.approx(0.)


@pytest.mark.parametrize('wired_port,held', [(None, True), (4, False), (100, False)])
def test_native_setpoint_inc_is_held_only_when_no_live_wire_addresses_it(wired_port, held):
    source = DgsCircuit()
    source.parse_dgs(str(DATA / 'bess_coupled_converter.dgs'))
    root = next(root for root in source.elmcomps if root.loc_name == 'Grid Forming Converter')
    entries = extract_elmcomp_direct_instances(source, root)
    entry = next(entry for entry in entries if entry.slot_id == '958')
    parsed = parse_dgs_block_definitions_from_circuit(source)[entry.type_id]
    block = build_standalone_blkdef_block_from_parsed_block(parsed)
    reference = next(variable for variable in block.in_vars if variable.name == 'Vref')
    port = next(index for index, names in enumerate(entry.get_slot_signal_groups(
        DgsSlotSignalDirection.Input)) if 'Vref' in names)
    # The central map also sees enclosing-frame supplies. Remove those exact
    # cables to construct a genuinely unwired setpoint, not merely an unwired
    # direct slot in an otherwise connected frame.
    connections = build_dynamic_connection_map(source)
    path = (root.ID, entry.element_id)
    supplied_by = set()
    for index, variable in enumerate(connections.variables):
        if (variable.instance_path == path and variable.name == 'Vref'
                and variable.category == DgsVariableCategory.INPUT):
            for edge in connections.group_details[connections.group_by_variable[index]].connection_indices:
                relation = connections.relations[edge]
                if relation.kind == DgsRelationKind.CABLE:
                    supplied_by.update(relation.source_ids)
    source.blksigs = [wire for wire in source.blksigs if wire.ID not in supplied_by]
    if wired_port is not None:
        wire = dgs_dev.BlkSig()
        wire.ID = 'BROKEN_SETPOINT_WIRE'
        wire.loc_name = 'Vref'
        wire.pnodfrom, wire.pnodto = 'producer', entry.slot_id
        wire.inodto = port if wired_port == 4 else wired_port
        source.blksigs.append(wire)
    initialization = DgsGraphicalInitialization(build_dynamic_connection_map(source), (root.ID,))
    if wired_port is not None:
        # Broken exported wires are rejected by the central source map before
        # initialization, rather than being mistaken for an unwired default.
        with pytest.raises(ValueError, match='missing source FID'):
            initialization.bindings.connection_map.get_graphical_nodes((root.ID,))
        return
    internalize_initialized_dgs_slot_inputs(block, parsed, entry, initialization)
    assert (reference in block.event_dict) is held
    assert (reference in block.in_vars) is not held
    if held:
        assert [variable.name for variable in block.event_dict[reference].get_vars()] == ['V1pcc']


def test_native_limit_signal_pins_keep_constant_limits_as_parameters():
    result = extract_root_slot_block_graphical_tree(
        str(DATA / 'bess_coupled_converter.dgs'), 'Synchronization Loop',
        root_name='Grid Forming Converter')
    assert result is not None
    limiter = next(block for block in result.view_block.children if block.name == 'Limit')
    assert limiter.in_vars[2].name == 'P_capab_high'
    assert limiter.in_vars[4].name == 'P_capab_low'
    assert limiter.in_vars[1] in limiter.event_dict
    assert limiter.in_vars[3] in limiter.event_dict
    assert limiter.in_vars[2] not in limiter.event_dict
    assert limiter.in_vars[4] not in limiter.event_dict


def test_native_bess_current_meter_keeps_exact_remote_reactor_power_after_assignment():
    grid = dgs_to_circuit(str(DATA / 'bess_coupled_converter.dgs'), use_dynamic_information=True,
                          dynamic_simulation_mode=DynamicSimulationMode.RMS)
    reactor = next(device for device in grid.series_reactances if device.idtag == '1007')
    converter = next(device for device in grid.vsc_devices if device.idtag == '1015')
    meter = next(block for block in converter.rms_model.get_all_blocks() if block.name == 'Current meter 1578')
    mapping = reactor.rms_model.external_mapping
    physical = {mapping[reference].uid for reference in (VarPowerFlowReferenceType.Pf,
                 VarPowerFlowReferenceType.Qf, VarPowerFlowReferenceType.Vmf, VarPowerFlowReferenceType.Vaf)}
    assert {variable.uid for variable in meter.in_vars} == physical
    assert len(meter.algebraic_eqs) == 6
    assert {variable.name for variable in meter.out_vars} == {'iar', 'iai', 'ibr', 'ibi', 'icr', 'ici'}
    assert mapping[VarPowerFlowReferenceType.Pf].uid != converter.rms_model.external_mapping[
        VarPowerFlowReferenceType.Pf].uid
    values = {mapping[VarPowerFlowReferenceType.Pf].uid: .8,
              mapping[VarPowerFlowReferenceType.Qf].uid: .3,
              mapping[VarPowerFlowReferenceType.Vmf].uid: 1.,
              mapping[VarPowerFlowReferenceType.Vaf].uid: 0.}
    values.update({variable.uid: 0. for variable in meter.out_vars})
    measured = {variable.name: -equation.eval_uid(values)
                for variable, equation in zip(meter.out_vars, meter.algebraic_eqs)}
    assert measured['iar'] == pytest.approx(.8*grid.Sbase/reactor.rate)
    assert measured['iai'] == pytest.approx(-.3*grid.Sbase/reactor.rate)
    assert sum(measured[name] for name in ('iar', 'ibr', 'icr')) == pytest.approx(0.)


@pytest.mark.parametrize('mode', [0, 1, 2])
def test_early_native_vsc_meter_applies_same_output_units(mode):
    path = DATA / 'bess_coupled_converter.dgs'
    source = DgsCircuit()
    source.parse_dgs(str(path))
    meter = next(meter for meter in source.staimeas if meter.loc_name == 'VSC Current')
    meter.i_mode, meter.Inom = mode, 2.
    grid = dgs_to_circuit(str(path), use_dynamic_information=False)
    importer = DynamicModelImport(source, grid, DynamicSimulationMode.RMS, Logger())
    references = [VarPowerFlowReferenceType.Vmt, VarPowerFlowReferenceType.Vat,
                  VarPowerFlowReferenceType.Pt, VarPowerFlowReferenceType.Qt]
    physical = {reference: Var(reference.value) for reference in references}
    spec = _DgsRmsMeasurementSpec(meter.ID, meter.loc_name, RmsPhysicalMeterKind.CURRENT,
                                  meter, [], False, physical_references=references)
    expression = importer._build_native_dgs_measurement_expression(spec, 'ir_A', physical, Block())
    assert expression is not None
    values = {physical[reference].uid: value for reference, value in zip(references, [1., 0., .8, .3])}
    converter = grid.vsc_devices[0]
    scale = (grid.Sbase/converter.rate if mode == 1
             else grid.Sbase/(math.sqrt(3.)*converter.bus_to.Vnom)/(2. if mode == 2 else 1.))
    assert expression.eval_uid(values) == pytest.approx(-.8*scale)


def test_coupled_bess_does_not_hold_solved_control_signals():
    from VeraGridEngine.Utils.Symbolic.symbolic import BinOp, Var
    grid = dgs_to_circuit(str(DATA / 'bess_coupled_converter.dgs'), use_dynamic_information=True,
                          dynamic_simulation_mode=DynamicSimulationMode.RMS)
    checked = 0
    for device in grid.get_all_elements_iter():
        if not hasattr(device, 'rms_model') or device.rms_model.empty():
            continue
        blocks = device.rms_model.get_all_blocks()
        solved = {variable.uid for block in blocks for variable in block.state_vars}
        for block in blocks:
            for equation in block.algebraic_eqs:
                if isinstance(equation, BinOp) and equation.op == '-' and isinstance(equation.left, Var):
                    solved.add(equation.left.uid)
        held = {variable.uid for block in blocks for variable in block.event_dict}
        assert not solved & held, device.name
        checked += 1
    assert checked > 0
