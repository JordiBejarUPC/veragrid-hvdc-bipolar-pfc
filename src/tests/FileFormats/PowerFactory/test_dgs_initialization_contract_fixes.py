"""Regressions for failures encountered by native BESS/VSC initialization."""
from pathlib import Path

import math

import numpy as np
import pytest

from VeraGridEngine.DataStructures.vsc_data import VscData
from VeraGridEngine.Devices.Branches.vsc import VSC
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Devices.Substation.bus import Bus
from VeraGridEngine.Devices.multi_circuit import MultiCircuit
from VeraGridEngine.IO.dgs.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.dgs_dynamic_connections import build_dynamic_connection_map, DgsVariableCategory, DgsRelationKind
from VeraGridEngine.IO.dgs.dgs_to_blocks import DgsGraphicalInitialization
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.IO.dgs.dynamic_models.dgs_adapter_block_from_native_dgs import build_dgs_elmvsc_block
from VeraGridEngine.IO.dgs.dgs_objects import StaVmea, StaImea, BlkSig, ElmSym, TypSym
from VeraGridEngine.IO.dgs.dgs_rms_measurement_binding import (
    _build_voltage_alias_expressions, _build_current_alias_expressions, _native_meter_output_aliases,
)
from VeraGridEngine.IO.dgs.dynamic_models.dynamic_model_import import DynamicModelImport, _DgsRmsMeasurementSpec
from VeraGridEngine.IO.dgs.dynamic_models.dgs_native_model_workflow import (
    _dgs_controller_slot_is_empty_or_disabled,
    _dgs_machine_can_hold_mechanical_power,
    _remove_equipment_owned_control_aliases,
)
from VeraGridEngine.Templates.Rms.buses.bus_rms_template import initialize_bus_rms
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var, Const
from VeraGridEngine.Utils.Symbolic.explicit_initialization_symbolic import build_explicit_init_graph
from VeraGridEngine.Utils.Symbolic.symbolic_io import duplicate_block
from VeraGridEngine.IO.dgs.dgs_to_blocks import (
    DgsSlotSignalDirection, extract_elmcomp_direct_instances,
    parse_dgs_block_definitions_from_circuit, build_standalone_blkdef_block_from_parsed_block,
    _internalize_initialized_dgs_slot_inputs, extract_root_slot_block_graphical_tree,
)
from VeraGridEngine.Templates.Rms.buses.shunt_template import get_dc_shunt_template
from VeraGridEngine.Simulations.Rms.problems.rms_terminal_power_assembly import resolve_rms_mapped_power_references
from VeraGridEngine.enumerations import VarPowerFlowReferenceType, DynamicSimulationMode, RmsPhysicalMeterKind
from VeraGridEngine.basic_structures import Logger

DATA = Path(__file__).resolve().parents[4] / 'trunk/native_options_pf2024'
NINE_BUS_DATA = Path(__file__).resolve().parents[2] / 'data/grids/DGS/native_nine_bus_pf2024'


def test_native_equipment_initialization_replaces_connected_controller_defaults():
    voltage = Var('VTD')
    bus_voltage = Var('Vm')
    local_state = Var('controller_state')
    child = Block(
        init_eqs={voltage: Const(0.0), local_state: Const(2.0)},
        diff_init_eqs={voltage: Const(0.0)},
        post_init_seed_eqs={voltage: Const(0.0), local_state: Const(2.0)},
    )
    control = Block(children=[child])
    equipment = Block(init_eqs={voltage: bus_voltage, bus_voltage: Const(1.0)})

    _remove_equipment_owned_control_aliases(control, equipment)
    equipment.children = [control]

    assert voltage not in child.init_eqs
    assert voltage not in child.diff_init_eqs
    assert voltage not in child.post_init_seed_eqs
    assert local_state in child.init_eqs
    assert local_state in child.post_init_seed_eqs
    initial, _, _, _ = build_explicit_init_graph(mdl=equipment)
    assert initial[voltage] is bus_voltage
    assert initial[local_state].value == 2.0


def test_sliced_vsc_uses_local_converter_and_negative_pole_indices():
    source = VscData(nelm=3, nbus=6)
    source.F[:] = [1, 1, 3]
    source.T[:] = [3, 3, 5]
    source.F_dcn[:] = [-1, 3, 1]
    source.control1_branch_idx[:] = [0, 1, 2]
    source.control2_branch_idx[:] = [0, -1, 2]
    source.control2_val[:] = [12., 34., 56.]
    indices = np.array([2, 0])
    buses = np.array([1, 3, 5])
    mapping = np.array([-1, 0, -1, 1, -1, 2])
    sliced = source.slice(indices, buses, mapping, None)
    assert sliced.control1_branch_idx.tolist() == [0, 1]
    assert sliced.control2_branch_idx.tolist() == [0, 1]
    assert sliced.control2_val.tolist() == [56., 12.]
    assert sliced.F_dcn.tolist() == [0, -1]
    assert source.control2_branch_idx.tolist() == [0, -1, 2]
    assert source.F_dcn.tolist() == [-1, 3, 1]


@pytest.mark.parametrize('controller_outserv', [0, 1])
def test_active_machine_without_an_enabled_composite_keeps_native_equilibrium(controller_outserv):
    path = NINE_BUS_DATA / 'nine_bus_avr_pss.dgs'
    source = DgsCircuit()
    source.parse_dgs(str(path))
    grid = dgs_to_circuit(str(path), use_dynamic_information=False)
    host = next(device for device in grid.generators if device.name == 'G2')
    controller = next(root for root in source.elmcomps if host.idtag in root.pelm)
    controller.outserv = controller_outserv
    importer = DynamicModelImport(source, grid, DynamicSimulationMode.RMS, Logger())

    importer._apply_uncontrolled_native_machines()

    if controller_outserv:
        assert host.rms_template is not None
        assert host.rms_template.name.startswith('DGS native uncontrolled ElmSym')
        held = {variable.name: expression for variable, expression in host.rms_model.event_dict.items()}
        assert {'pt', 've'} <= set(held)
        assert any(block.state_vars for block in host.rms_model.get_all_blocks())
        assert all(variable.name not in ('pt', 've') for variable in host.rms_model.in_vars)
    else:
        assert host.rms_template is None


@pytest.mark.parametrize('state,expected', [
    ('enabled', False), ('disabled', True), ('empty', True),
    ('unresolved', False), ('missing', False),
])
def test_native_command_fallback_requires_explicit_absence_of_controller(state, expected):
    source = DgsCircuit()
    source.parse_dgs(str(NINE_BUS_DATA / 'nine_bus_avr_pss.dgs'))
    machine = next(machine for machine in source.elmsyms if machine.loc_name == 'G2')
    root = next(root for root in source.elmcomps if machine.ID in root.pelm)
    entry = next(entry for entry in extract_elmcomp_direct_instances(source, root)
                 if entry.slot_name == 'Avr Slot')
    controller = next(controller for controller in source.elmdsls if controller.ID == entry.element_id)
    if state == 'disabled':
        controller.outserv = 1
    elif state == 'empty':
        entry.element_id = None
    elif state == 'unresolved':
        entry.slot_reference_is_resolved = False
    elif state == 'missing':
        entry.element_id = 'MISSING'

    assert _dgs_controller_slot_is_empty_or_disabled(entry, source) is expected


@pytest.mark.parametrize('broken_wire', [False, True])
def test_native_machine_without_mechanical_input_holds_equilibrium_but_rejects_broken_wire(broken_wire):
    path = NINE_BUS_DATA / 'nine_bus_avr_pss.dgs'
    source = DgsCircuit()
    source.parse_dgs(str(path))
    grid = dgs_to_circuit(str(path), use_dynamic_information=False)
    host = next(device for device in grid.generators if device.name == 'G2')
    root = next(root for root in source.elmcomps if host.idtag in root.pelm)
    machine = next(entry for entry in extract_elmcomp_direct_instances(source, root)
                   if entry.element_id == host.idtag)
    mechanical_port = next(index for index, names in enumerate(
        machine.get_slot_signal_groups(DgsSlotSignalDirection.Input)) if 'pt' in names)
    source.blksigs = [wire for wire in source.blksigs
                      if not (str(wire.pnodto).lstrip('#') == machine.slot_id
                              and wire.inodto == mechanical_port)]
    if broken_wire:
        wire = BlkSig()
        wire.ID = 'BROKEN_MECHANICAL_INPUT'
        wire.loc_name = 'pt'
        wire.pnodfrom = 'MISSING_PRODUCER'
        wire.pnodto = machine.slot_id
        wire.inodto = mechanical_port
        wire.iconfrom = 0
        wire.iconto = 0
        source.blksigs.append(wire)
    source.elmcomps = [root]
    importer = DynamicModelImport(source, grid, DynamicSimulationMode.RMS, Logger())

    importer.convert_and_add_templates()
    importer.apply_templates_to_devices()

    if broken_wire:
        assert host.rms_template is None
    else:
        assert host.rms_template is not None
        held = {variable.name for block in host.rms_model.get_all_blocks() for variable in block.event_dict}
        assert 'pt' in held


@pytest.mark.parametrize('motor,active_power,power_factor,expected', [
    (0, 10.0, .9, True),
    (1, 0.0, 1e-8, True),
    (1, 10.0, 1e-8, False),
    (1, 0.0, .9, False),
    (1, 0.0, 0.0, False),
])
def test_uncontrolled_mechanical_power_preserves_the_synchronous_condenser_case(
        motor, active_power, power_factor, expected):
    source = ElmSym()
    source.i_mot, source.pgini, source.typ_id = motor, active_power, 'TYPE'
    machine_type = TypSym()
    machine_type.ID, machine_type.cosn = 'TYPE', power_factor
    circuit = DgsCircuit()
    circuit.typsyms = [machine_type]

    assert _dgs_machine_can_hold_mechanical_power(source, circuit) is expected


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


def test_dc_shunt_exposes_conductive_power_without_reactive_power_or_angle():
    block = get_dc_shunt_template(VarFactory()).block
    assert set(block.external_mapping) == {VarPowerFlowReferenceType.Vdc, VarPowerFlowReferenceType.P}
    assert len(resolve_rms_mapped_power_references(block, bus_index=0, bus_is_dc=True)) == 1
    voltage = block.in_vars[0]
    power = block.out_vars[0]
    conductance = next(iter(block.event_dict))
    values = {voltage.uid: -.8, power.uid: -.032, conductance.uid: .05}
    assert block.algebraic_eqs[0].eval_uid(values) == pytest.approx(0.)


def test_remote_phase_voltage_meter_keeps_its_bus_identity_when_duplicated():
    circuit = MultiCircuit()
    bus = Bus(name='Measured PCC', Vnom=33.)
    circuit.add_bus(bus)
    initialize_bus_rms(bus, circuit.var_factory)
    meter = StaVmea()
    meter.ID, meter.pbusbar, meter.nominalFreq = 'voltage', bus.idtag, 50.
    importer = DynamicModelImport(DgsCircuit(), circuit, DynamicSimulationMode.RMS, Logger())
    spec = _DgsRmsMeasurementSpec('voltage', 'PCC voltage', RmsPhysicalMeterKind.VOLTAGE,
                                  meter, [], False)
    expression = importer._build_native_dgs_measurement_expression(spec, 'ui_B', {})
    assert expression is not None
    inputs = list(expression.get_vars())
    output = circuit.var_factory.add_var('measured_voltage')
    model = Block(in_vars=inputs, out_vars=[output], algebraic_vars=[output],
                  algebraic_eqs=[output-expression])
    cloned = duplicate_block(model, circuit.var_factory, preserve_external_network_connections=True)
    bus_values = {bus.rms_model.external_mapping[VarPowerFlowReferenceType.Vm].uid: 1.,
                  bus.rms_model.external_mapping[VarPowerFlowReferenceType.Va].uid: 0.}
    assert {variable.uid for variable in cloned.in_vars} <= set(bus_values)
    values = dict(bus_values)
    values[cloned.out_vars[0].uid] = -math.sqrt(3.)/2.
    assert cloned.algebraic_eqs[0].eval_uid(values) == pytest.approx(0.)
    aliases = _build_voltage_alias_expressions(meter, ['fe', 'fref'], bus)
    assert aliases['fe'].eval_uid({}) == aliases['fref'].eval_uid({}) == 1.


def test_native_bess_phase_current_channels_follow_pin_ordinals_and_converter_sign():
    source = DgsCircuit()
    source.parse_dgs(str(DATA / 'bess_coupled_converter.dgs'))
    channels = _native_meter_output_aliases(source, '951')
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
    meter = StaImea()
    meter.i_mode = 0
    expressions = _build_current_alias_expressions(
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
        wire = BlkSig()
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
    _internalize_initialized_dgs_slot_inputs(block, parsed, entry, initialization)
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


@pytest.mark.parametrize('cell_voltage', [200., 300.])
def test_mmc_modulation_seed_uses_initialized_cell_voltage(cell_voltage):
    block = build_dgs_elmvsc_block(100., 100., 110., 100., 100., 300., 1000., .01, .1)
    variables = {variable.name: variable for variable in block.in_vars+block.out_vars}
    values = {variable.uid: 0. for variable in variables.values()}
    values.update({variables['Vm'].uid: 1., variables['Ucap'].uid: cell_voltage,
                   variables['Vdc_positive'].uid: cell_voltage/200.,
                   variables['Vdc_negative'].uid: -cell_voltage/200.})
    for name in ('Pmr', 'Pmi'):
        values[variables[name].uid] = block.init_eqs[variables[name]].eval_uid(values)
    # Half-bridge Ucap follows the actual span; full-bridge may retain nominal
    # Ucap. Both must start on the same AC voltage law used during simulation.
    assert block.algebraic_eqs[0].eval_uid(values) == pytest.approx(0., abs=1e-10)
    assert block.algebraic_eqs[1].eval_uid(values) == pytest.approx(0., abs=1e-10)
