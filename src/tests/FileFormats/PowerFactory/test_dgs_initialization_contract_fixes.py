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
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.IO.dgs.dynamic_models.dgs_adapter_block_from_native_dgs import build_dgs_elmvsc_block
from VeraGridEngine.IO.dgs.dgs_objects import StaVmea, StaImea, BlkSig
from VeraGridEngine.IO.dgs.dgs_rms_measurement_binding import (
    _build_voltage_alias_expressions, _build_current_alias_expressions, _native_meter_output_aliases,
)
from VeraGridEngine.IO.dgs.dynamic_models.dynamic_model_import import DynamicModelImport, _DgsRmsMeasurementSpec
from VeraGridEngine.Templates.Rms.buses.bus_rms_template import initialize_bus_rms
from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic_io import duplicate_block
from VeraGridEngine.IO.dgs.dgs_to_blocks import (
    DgsSlotSignalDirection, _populate_direct_slot_connected_signals, extract_elmcomp_direct_instances,
    parse_dgs_block_definitions_from_circuit, build_standalone_blkdef_block_from_parsed_block,
    _internalize_initialized_dgs_slot_inputs, extract_root_slot_block_graphical_tree,
)
from VeraGridEngine.Templates.Rms.buses.shunt_template import get_dc_shunt_template
from VeraGridEngine.Simulations.Rms.problems.rms_terminal_power_assembly import resolve_rms_mapped_power_references
from VeraGridEngine.enumerations import VarPowerFlowReferenceType, DynamicSimulationMode, RmsPhysicalMeterKind
from VeraGridEngine.basic_structures import Logger

DATA = Path(__file__).resolve().parents[4] / 'src/tests/data/grids/DGS/native_options_pf2024'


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


def test_native_scalar_ordinals_normalize_semicolon_cell_without_losing_pins():
    source = DgsCircuit()
    source.parse_dgs(str(DATA / 'bess_coupled_converter.dgs'))
    root = next(root for root in source.elmcomps if root.loc_name == 'Grid Forming Converter')
    entries = extract_elmcomp_direct_instances(source, root)
    capability = next(entry for entry in entries if entry.slot_name == 'Capb_block')
    assert len(capability.get_slot_signal_groups(DgsSlotSignalDirection.Input)) == 1
    _populate_direct_slot_connected_signals(source, entries)
    groups = capability.get_slot_signal_groups(DgsSlotSignalDirection.Input)
    assert groups[9] == ['FRT_pos_flag'] and groups[10] == ['FRT_neg_flag']
    assert len(groups) == 14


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
    _populate_direct_slot_connected_signals(source, entries)
    entry = next(entry for entry in entries if entry.slot_id == '958')
    parsed = parse_dgs_block_definitions_from_circuit(source)[entry.type_id]
    block = build_standalone_blkdef_block_from_parsed_block(parsed)
    reference = next(variable for variable in block.in_vars if variable.name == 'Vref')
    port = next(index for index, names in enumerate(entry.get_slot_signal_groups(
        DgsSlotSignalDirection.Input)) if 'Vref' in names)
    if wired_port is not None:
        wire = BlkSig()
        wire.pnodfrom, wire.pnodto = 'producer', entry.slot_id
        wire.inodto = port if wired_port == 4 else wired_port
        source.blksigs.append(wire)
    _internalize_initialized_dgs_slot_inputs(block, parsed, entry, source)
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
